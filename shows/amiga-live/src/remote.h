/* The Jukebox's side of the network: two small requests between programs, and never more than PATIENCE for both
 * together. A server that is off costs a list at most those 2 seconds per item. */
#include <proto/bsdsocket.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <netinet/in.h>
#include <errno.h>

struct Library *SocketBase;
static LONG neterr;
static char remote_hosts[200];
static long remote_port = 8091;
static int remote_good;                         /* the address that answered last: asked first */

#define PATIENCE 100                            /* ticks: 2 s */

/* waits until the socket can be read or written, at most "limit" ticks */
static int wait_for(LONG s, int writing, long limit)
{
    fd_set f; struct __timeval tv;
    if (limit <= 0) return 0;
    FD_ZERO(&f); FD_SET(s, &f); memset(&tv, 0, sizeof tv);
    tv.tv_sec = limit / 50; tv.tv_usec = (limit % 50) * 20000;
    return WaitSelect(s + 1, writing ? 0 : &f, writing ? &f : 0, 0, &tv, 0) > 0;
}

/* one GET from one address; the body goes to "body" (it must end with a line END). 0 = no good answer */
static int get_from(const char *host, const char *path, char *body, int size, ULONG deadline, long connect_limit)
{
    static char req[400], back[600];
    struct sockaddr_in a; LONG s, one = 1, err = 0, n, len = 0, elen = sizeof err;
    char *b;
    int ok = 0;
    long left = (long)(deadline - ticks());
    memset(&a, 0, sizeof a); a.sin_family = AF_INET; a.sin_port = htons(remote_port); a.sin_addr.s_addr = inet_addr((char *)host);
    if (left <= 0 || (s = socket(AF_INET, SOCK_STREAM, 0)) < 0) return 0;
    IoctlSocket(s, FIONBIO, (char *)&one);
    if (connect(s, (struct sockaddr *)&a, sizeof a) < 0 && neterr != EINPROGRESS) goto out;
    if (!wait_for(s, 1, left < connect_limit ? left : connect_limit)) goto out;
    getsockopt(s, SOL_SOCKET, SO_ERROR, &err, (socklen_t *)&elen);
    sprintf(req, "GET %.300s HTTP/1.0\r\nHost: %.47s\r\nConnection: close\r\n\r\n", path, host);
    if (err || send(s, req, strlen(req), 0) != (LONG)strlen(req)) goto out;
    while (len < (LONG)sizeof back - 1 && wait_for(s, 0, (long)(deadline - ticks()))) {
        if ((n = recv(s, back + len, sizeof back - 1 - len, 0)) <= 0) break;
        len += n; back[len] = 0;
        if (strstr(back, "\nEND\n")) break;
    }
    back[len] = 0;
    if (len > 12 && !strncmp(back + 8, " 200", 4) && (b = strstr(back, "\r\n\r\n")) && strstr(b, "END\n")) {
        strncpy(body, b + 4, size - 1); body[size - 1] = 0; ok = 1;
    }
out:
    CloseSocket(s);
    return ok;
}

/* tries the addresses, the last good one first */
static int remote_get(const char *path, char *body, int size, ULONG deadline)
{
    char hosts[4][48];
    int n = 0, i, k = 0;
    const char *p = remote_hosts;
    if (!SocketBase) return 0;
    while (*p && n < 4) {
        for (k = 0; *p && *p != ','; p++) if (k < 47) hosts[n][k++] = *p;
        hosts[n][k] = 0;
        if (*p) p++;
        if (k) n++;
    }
    for (i = 0; i < n; i++) {
        int h = (remote_good + i) % n;
        if (get_from(hosts[h], path, body, size, deadline, i == n - 1 ? PATIENCE : PATIENCE / 2)) { remote_good = h; return 1; }
    }
    return 0;
}

static void url_encode(char *to, const char *from, int size)
{
    static const char hex[] = "0123456789ABCDEF";
    for (; *from && size > 4; from++) {
        unsigned char c = *from;
        if ((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9')) { *to++ = c; size--; }
        else { *to++ = '%'; *to++ = hex[c >> 4]; *to++ = hex[c & 15]; size -= 3; }
    }
    *to = 0;
}
