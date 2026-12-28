/* Kubo: the Amiga tells KuboShow Live which scene to show.
 *
 *   Kubo HOST/A,SCENE/A,PORT/K/N,WAIT/K/N        Kubo 192.0.2.10 "Dune 2"
 *
 * One POST to /api/scene. It never waits longer than WAIT seconds (default 3): a KuboShow that is off must not stop
 * the list. HOST may be several addresses separated by commas; the first one that answers wins. Returns 0, or 5. */
#include <exec/types.h>
#include <dos/dos.h>
#include <proto/exec.h>
#include <proto/dos.h>
#include <proto/bsdsocket.h>
#include <sys/types.h>
#include <sys/socket.h>
#include <sys/ioctl.h>
#include <netinet/in.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>

struct Library *SocketBase;
static LONG neterr;

static int wait_for(LONG s, int writing, long secs)
{
    fd_set f; struct __timeval tv;
    FD_ZERO(&f); FD_SET(s, &f); memset(&tv, 0, sizeof tv); tv.tv_sec = secs;
    return WaitSelect(s + 1, writing ? 0 : &f, writing ? &f : 0, 0, &tv, 0) > 0;
}

static int post(const char *host, int port, const char *scene, long secs)
{
    static char body[256], req[700], back[64]; char *o = body; const char *c;
    struct sockaddr_in a; LONG s, one = 1, n, len, err; int ok = 0;

    o += sprintf(o, "{\"action\":\"launch\",\"name\":\"");
    for (c = scene; *c && o < body + 200; c++) { if (*c == '"' || *c == '\\') *o++ = '\\'; *o++ = *c; }
    strcpy(o, "\"}");
    len = sprintf(req, "POST /api/scene HTTP/1.0\r\nHost: %s:%d\r\nContent-Type: application/json\r\n"
                       "Content-Length: %ld\r\nConnection: close\r\n\r\n%s", host, port, (long)strlen(body), body);
    memset(&a, 0, sizeof a); a.sin_family = AF_INET; a.sin_port = htons(port); a.sin_addr.s_addr = inet_addr((char *)host);
    if ((s = socket(AF_INET, SOCK_STREAM, 0)) < 0) return 0;
    IoctlSocket(s, FIONBIO, (char *)&one);
    if (connect(s, (struct sockaddr *)&a, sizeof a) < 0 && neterr != EINPROGRESS) goto out;
    if (!wait_for(s, 1, secs)) goto out;
    err = 0; n = sizeof err; getsockopt(s, SOL_SOCKET, SO_ERROR, &err, (socklen_t *)&n);
    if (err || send(s, req, len, 0) != len) goto out;
    if (wait_for(s, 0, secs) && (n = recv(s, back, sizeof back - 1, 0)) > 12) { back[n] = 0; ok = !strncmp(back + 8, " 200", 4); }
out:
    CloseSocket(s);
    return ok;
}

int main(void)
{
    LONG arg[4] = {0}; struct RDArgs *rd; int rc = 5; char *h, *next;
    if (!(rd = ReadArgs((STRPTR)"HOST/A,SCENE/A,PORT/K/N,WAIT/K/N", arg, 0))) { PrintFault(IoErr(), (STRPTR)"Kubo"); return 10; }
    if ((SocketBase = OpenLibrary((STRPTR)"bsdsocket.library", 4))) {
        SetErrnoPtr(&neterr, sizeof neterr);
        for (h = (char *)arg[0]; h && *h && rc; h = next) {
            if ((next = strchr(h, ','))) *next++ = 0;
            if (post(h, arg[2] ? *(LONG *)arg[2] : 8090, (char *)arg[1], arg[3] ? *(LONG *)arg[3] : 3)) rc = 0;
        }
        CloseLibrary(SocketBase);
    }
    if (rc) puts("Kubo: no answer");
    FreeArgs(rd);
    return rc;
}
