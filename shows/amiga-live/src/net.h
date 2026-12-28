/* The Wall's side of the network: one HTTP GET at a time, never blocking. net_step() is called once a frame and does
 * one small step; a server that is off, slow or gone costs the picture nothing. */
#include <proto/bsdsocket.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <netinet/in.h>
#include <errno.h>

struct Library *SocketBase;
static LONG neterr;

#define NET_HOSTS 4
#define NET_PATIENCE 150            /* frames: 3 s for a whole exchange */
static struct {
    char hosts[NET_HOSTS][48];
    int nhosts, host, port, state, len, fails;
    LONG s;
    ULONG deadline, next;
    char req[256], back[1400];
} net;

enum { N_IDLE, N_CONNECT, N_RECV };

static void net_init(const char *list, int port)
{
    const char *p = list;
    memset(&net, 0, sizeof net);
    net.s = -1; net.port = port;
    while (p && *p && net.nhosts < NET_HOSTS) {
        int n = 0;
        while (*p && *p != ',') { if (n < 47) net.hosts[net.nhosts][n++] = *p; p++; }
        if (*p) p++;
        if (n) net.nhosts++;
    }
    if (net.nhosts && (SocketBase = OpenLibrary((STRPTR)"bsdsocket.library", 4))) SetErrnoPtr(&neterr, sizeof neterr);
}

static void net_drop(void) { if (net.s >= 0) CloseSocket(net.s); net.s = -1; net.state = N_IDLE; }

static void net_end(void) { if (SocketBase) { net_drop(); CloseLibrary(SocketBase); SocketBase = 0; } }

static void net_fail(ULONG now)
{
    net_drop();
    net.fails++;
    net.host = (net.host + 1) % net.nhosts;                 /* the next address, and a short rest once all failed */
    net.next = now + (net.fails % net.nhosts ? 5 : 100);
}

static int net_ready(int writing)
{
    fd_set f; struct __timeval tv;
    FD_ZERO(&f); FD_SET(net.s, &f); memset(&tv, 0, sizeof tv);
    return WaitSelect(net.s + 1, writing ? 0 : &f, writing ? &f : 0, 0, &tv, 0) > 0;
}

/* 1 = the Wall may ask again now */
static int net_due(ULONG now) { return SocketBase && net.state == N_IDLE && (LONG)(now - net.next) >= 0; }

static void net_get(const char *path, ULONG now)
{
    struct sockaddr_in a; LONG one = 1;
    memset(&a, 0, sizeof a);
    a.sin_family = AF_INET; a.sin_port = htons(net.port); a.sin_addr.s_addr = inet_addr((char *)net.hosts[net.host]);
    if ((net.s = socket(AF_INET, SOCK_STREAM, 0)) < 0) { net_fail(now); return; }
    IoctlSocket(net.s, FIONBIO, (char *)&one);
    if (connect(net.s, (struct sockaddr *)&a, sizeof a) < 0 && neterr != EINPROGRESS) { net_fail(now); return; }
    sprintf(net.req, "GET %.180s HTTP/1.0\r\nHost: %.47s\r\nConnection: close\r\n\r\n", path, net.hosts[net.host]);
    net.len = 0; net.state = N_CONNECT; net.deadline = now + NET_PATIENCE;
}

/* returns the body of an answer that has just arrived complete (it ends with a line "END"), else 0 */
static char *net_step(ULONG now)
{
    LONG n, err = 0, size = sizeof err;
    char *body;
    if (!SocketBase || net.state == N_IDLE) return 0;
    if ((LONG)(now - net.deadline) > 0) { net_fail(now); return 0; }
    if (net.state == N_CONNECT) {
        if (!net_ready(1)) return 0;
        getsockopt(net.s, SOL_SOCKET, SO_ERROR, &err, (socklen_t *)&size);
        if (err || send(net.s, net.req, strlen(net.req), 0) != (LONG)strlen(net.req)) { net_fail(now); return 0; }
        net.state = N_RECV;
        return 0;
    }
    if (!net_ready(0)) return 0;
    n = recv(net.s, net.back + net.len, sizeof net.back - 1 - net.len, 0);
    if (n < 0) { if (neterr != EWOULDBLOCK) net_fail(now); return 0; }
    net.len += n;
    net.back[net.len] = 0;
    if (n > 0 && net.len < (int)sizeof net.back - 1 && !strstr(net.back, "\nEND\n")) return 0;
    body = strstr(net.back, "\r\n\r\n");
    if (strncmp(net.back + 8, " 200", 4) || !body || !strstr(body, "\nEND\n")) { net_fail(now); return 0; }
    net_drop();
    net.fails = 0;
    net.next = now + 50;                                    /* about once a second */
    return body + 4;
}
