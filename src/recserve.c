/* recserve - tiny read-only HTTP server for the camera's SD card recordings.
 *   recserve <port> <allowed-ip>[,<ip>...] [record-dir] [KB/s per video]
 * GET /status                      card=ok|none|error, total_mb=, free_mb=  (no card is a normal state, never a crash)
 * GET /days                          day folders, one per line (names are UTC)
 * GET /clips/YYYYMMDD                clip names HHMMSS, one per line
 * GET /events                        raw data.db (8-byte records: u32 start, u8 seconds, u8 0, u8 0, u8 type 0=clip 1=motion)
 * GET /file/YYYYMMDD/HHMMSS.mp4      video, supports a single Range
 * Nothing else is reachable: names are accepted only as digits, files are opened O_RDONLY, other peers are dropped.
 * Low priority, at most 2 videos at a time, limited speed, so live view and recording come first. */
#define _GNU_SOURCE
#include <arpa/inet.h>
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/file.h>
#include <sys/prctl.h>
#include <sys/resource.h>
#include <sys/socket.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#define MAX_CONN 6
#define MAX_VIDEO 2
#define CHUNK 32768
#define MNT "/mnt/sdcard"

static const char *dir = "/mnt/sdcard/record";
static int kbps = 1500;

static int wr(int s, const char *b, size_t n){
    while (n){ ssize_t k = send(s, b, n, MSG_NOSIGNAL); if (k <= 0){ if (k < 0 && errno == EINTR) continue; return -1; } b += k; n -= k; }
    return 0;
}
static void head(int s, const char *st, const char *type, long long len, const char *extra){
    char h[512]; int n = snprintf(h, sizeof h, "HTTP/1.1 %s\r\nContent-Type: %s\r\nContent-Length: %lld\r\nConnection: close\r\n%s\r\n", st, type, len, extra);
    wr(s, h, n);
}
static void fail(int s, const char *st){ head(s, st, "text/plain", 0, ""); }
static int digits(const char *p, int n){ for (int i = 0; i < n; i++) if (p[i] < '0' || p[i] > '9') return 0; return 1; }
static int cmp(const void *a, const void *b){ return strcmp((const char *)a, (const char *)b); }

/* names of `len` digits followed by `suffix`, sorted */
static void list(int s, const char *path, int len, const char *suffix){
    DIR *d = opendir(path); if (!d){ fail(s, "404 Not Found"); return; }
    size_t n = 0, cap = 256; char (*v)[12] = malloc(cap * 12); struct dirent *e;
    while (v && (e = readdir(d))){
        if (strlen(e->d_name) != len + strlen(suffix) || !digits(e->d_name, len) || strcmp(e->d_name + len, suffix)) continue;
        if (n == cap){ void *q = realloc(v, (cap *= 2) * 12); if (!q) break; v = q; }
        memcpy(v[n], e->d_name, len); v[n][len] = 0; n++;
    }
    closedir(d); if (!v){ fail(s, "500 Error"); return; }
    qsort(v, n, 12, cmp);
    char *o = malloc(n * (len + 1) + 1); if (!o){ fail(s, "500 Error"); return; }
    for (size_t i = 0; i < n; i++){ memcpy(o + i * (len + 1), v[i], len); o[i * (len + 1) + len] = '\n'; }
    head(s, "200 OK", "text/plain", n * (len + 1), "Cache-Control: no-store\r\n"); wr(s, o, n * (len + 1));
}
/* Without a card MNT is just an empty folder, so look at the mount table. */
static const char *card(unsigned long *total, unsigned long *avail){
    const char *root = dir; struct statvfs v; struct stat st;
    if (!strncmp(dir, MNT, sizeof MNT - 1)){
        char l[512]; int on = 0; FILE *f = fopen("/proc/mounts", "r"); root = MNT;
        while (f && fgets(l, sizeof l, f)) if (strstr(l, " " MNT " ")) on = 1;
        if (f) fclose(f);
        if (!on) return "none";
    } else if (stat(dir, &st)) return "none";
    if (statvfs(root, &v)) return "error";
    *total = (unsigned long long)v.f_blocks * v.f_frsize >> 20; *avail = (unsigned long long)v.f_bavail * v.f_frsize >> 20;
    DIR *d = opendir(root); if (!d) return "error";
    errno = 0; readdir(d); int bad = errno; closedir(d); return bad ? "error" : "ok";
}
static void status(int s){
    unsigned long a = 0, b = 0; const char *c = card(&a, &b); char o[96];
    int n = snprintf(o, sizeof o, "card=%s\ntotal_mb=%lu\nfree_mb=%lu\n", c, a, b);
    head(s, "200 OK", "text/plain", n, "Cache-Control: no-store\r\n"); wr(s, o, n);
}
static int slot(void){
    char p[40]; int fd[MAX_VIDEO];
    for (int i = 0; i < MAX_VIDEO; i++){ snprintf(p, sizeof p, "/tmp/.recserve.%d", i); fd[i] = open(p, O_CREAT | O_RDWR | O_CLOEXEC | O_NOFOLLOW, 0600); }
    for (int t = 0; t < 50; t++){ for (int i = 0; i < MAX_VIDEO; i++) if (fd[i] >= 0 && !flock(fd[i], LOCK_EX | LOCK_NB)) return 0; usleep(100000); }
    return -1;                                  /* the lock is released when the process ends */
}
static void file(int s, const char *path, const char *type, const char *range, int video, int headonly){
    int f = open(path, O_RDONLY | O_NOFOLLOW); struct stat st;
    if (f < 0 || fstat(f, &st) || !S_ISREG(st.st_mode)){ fail(s, "404 Not Found"); return; }
    long long size = st.st_size, a = 0, b = size - 1; int part = 0; char x[160] = "Accept-Ranges: bytes\r\n";
    if (range && !strncmp(range, "bytes=", 6) && !strchr(range, ',')){
        const char *r = range + 6; char *e;
        if (*r == '-'){ long long k = strtoll(r + 1, &e, 10); if (e != r + 1 && k > 0){ a = k < size ? size - k : 0; part = 1; } }
        else if (*r >= '0' && *r <= '9'){ a = strtoll(r, &e, 10); if (*e == '-'){ part = 1; if (e[1] >= '0' && e[1] <= '9'){ long long k = strtoll(e + 1, NULL, 10); if (k < b) b = k; } } else a = 0; }
        if (part && (a >= size || a > b)){ snprintf(x, sizeof x, "Content-Range: bytes */%lld\r\n", size); head(s, "416 Range Not Satisfiable", type, 0, x); return; }
    }
    if (video && !headonly && slot()){ head(s, "503 Busy", "text/plain", 0, "Retry-After: 2\r\n"); return; }
    if (part) snprintf(x, sizeof x, "Accept-Ranges: bytes\r\nContent-Range: bytes %lld-%lld/%lld\r\n", a, b, size);
    head(s, part ? "206 Partial Content" : "200 OK", type, b - a + 1, x);
    if (headonly) return;
    static char buf[CHUNK]; struct timespec t0, t; long long sent = 0, left = b - a + 1; clock_gettime(CLOCK_MONOTONIC, &t0);
    if (lseek(f, a, SEEK_SET) < 0) return;
    while (left > 0){
        ssize_t k = read(f, buf, left < CHUNK ? left : CHUNK); if (k <= 0 || wr(s, buf, k)) break;
        left -= k; sent += k;
        if (video){                             /* first 1 MB unpaced: quick start */
            clock_gettime(CLOCK_MONOTONIC, &t);
            long long us = (t.tv_sec - t0.tv_sec) * 1000000LL + (t.tv_nsec - t0.tv_nsec) / 1000, due = sent > 1048576 ? (sent - 1048576) * 1000000LL / (kbps * 1024LL) : 0;
            if (due > us) usleep(due - us > 500000 ? 500000 : due - us);
        }
    }
    posix_fadvise(f, 0, 0, POSIX_FADV_DONTNEED);
}
static void serve(int s){
    char q[4096]; size_t n = 0; q[0] = 0;
    while (!strstr(q, "\r\n\r\n")){
        if (n >= sizeof q - 1){ fail(s, "431 Too Large"); return; }
        ssize_t k = recv(s, q + n, sizeof q - 1 - n, 0); if (k <= 0) return; n += k; q[n] = 0; if (strlen(q) != n) return;
    }
    int ho = !strncmp(q, "HEAD ", 5); if (!ho && strncmp(q, "GET ", 4)){ fail(s, "405 Method Not Allowed"); return; }
    char *p = q + (ho ? 5 : 4), *e = strpbrk(p, " \r"), *range = NULL; if (!e || *e != ' '){ fail(s, "400 Bad Request"); return; }
    *e = 0; char path[256];
    for (char *l = strstr(e + 1, "\r\n"); l; l = strstr(l, "\r\n")){ l += 2; if (!strncasecmp(l, "Range:", 6)){ range = l + 6; while (*range == ' ') range++; char *z = strstr(range, "\r\n"); if (z) *z = 0; break; } }
    size_t L = strlen(p);
    if (!strcmp(p, "/status")) status(s);
    else if (!strcmp(p, "/days")) list(s, dir, 8, "");
    else if (!strcmp(p, "/events")){ snprintf(path, sizeof path, "%s/data.db", dir); file(s, path, "application/octet-stream", NULL, 0, ho); }
    else if (L == 15 && !strncmp(p, "/clips/", 7) && digits(p + 7, 8)){ snprintf(path, sizeof path, "%s/%s", dir, p + 7); list(s, path, 6, ".mp4"); }
    else if (L == 25 && !strncmp(p, "/file/", 6) && digits(p + 6, 8) && p[14] == '/' && digits(p + 15, 6) && !strcmp(p + 21, ".mp4")){ snprintf(path, sizeof path, "%s/%s", dir, p + 6); file(s, path, "video/mp4", range, 1, ho); }
    else fail(s, "404 Not Found");
}
int main(int c, char **v){
    if (c < 3){ fprintf(stderr, "usage: recserve <port> <allowed-ip>[,<ip>] [dir] [KB/s]\n"); return 2; }
    if (c > 3) dir = v[3];
    if (c > 4 && atoi(v[4]) > 0) kbps = atoi(v[4]);
    in_addr_t ok[8]; int nok = 0; for (char *t = strtok(v[2], ","); t && nok < 8; t = strtok(NULL, ",")){ struct in_addr a; if (!inet_aton(t, &a)){ fprintf(stderr, "bad address %s\n", t); return 2; } ok[nok++] = a.s_addr; }
    int l = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0), one = 1, kids = 0; setsockopt(l, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    struct sockaddr_in a = { .sin_family = AF_INET, .sin_port = htons(atoi(v[1])), .sin_addr.s_addr = INADDR_ANY };
    if (!nok || bind(l, (void *)&a, sizeof a) || listen(l, 8)){ perror("recserve"); return 1; }
    setpriority(PRIO_PROCESS, 0, 10);
    for (;;){
        socklen_t n = sizeof a; int s = accept(l, (void *)&a, &n), i;
        while (waitpid(-1, NULL, WNOHANG) > 0) kids--;
        if (s < 0){ usleep(100000); continue; }
        for (i = 0; i < nok && ok[i] != a.sin_addr.s_addr; i++);
        if (i == nok){ close(s); continue; }
        if (kids >= MAX_CONN){ fail(s, "503 Busy"); close(s); continue; }
        pid_t p = fork();
        if (!p){ prctl(PR_SET_PDEATHSIG, SIGTERM); close(l); struct timeval r = { 10, 0 }, w = { 30, 0 }; setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &r, sizeof r); setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &w, sizeof w); serve(s); shutdown(s, SHUT_WR); close(s); _exit(0); }
        if (p > 0) kids++;
        close(s);
    }
}
