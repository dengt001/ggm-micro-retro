/*
 * iotrace.c - ptrace syscall recorder for the stock SEGA app.
 *
 * Installed as /mnt/UDISK/system/app on the Game Gear Micro. It runs the stock
 * app under ptrace for a few seconds and records every open/openat, ioctl
 * (with the raw argument bytes) and small write, so we can see exactly which
 * devices it touches and what layer payload it sends.
 *
 * ARM EABI: syscall number in r7 (pt_regs offset 28), args r0..r5 (offsets
 * 0,4,8,12,16,20), pc at offset 60.
 */
#define _GNU_SOURCE
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <sys/ptrace.h>
#include <sys/wait.h>
#include <sys/types.h>

#define NR_WRITE   4
#define NR_OPEN    5
#define NR_IOCTL   54
#define NR_OPENAT  322

#define OFF_R0 0
#define OFF_R1 4
#define OFF_R2 8
#define OFF_R7 28
#define OFF_PC 60

#define MAXFD 64
#define MAXT  32
#define DUMP  160

static int g_fd = -1;
static pid_t g_child;
static int g_lines;
static int g_stop;

struct fdent { int fd; char path[96]; };
static struct fdent g_fds[MAXFD];
static int g_nfd;

struct tstate {
	pid_t pid;
	int in;
	unsigned long nr, a0, a1, a2;
	char path[96];
	int valid;
};
static struct tstate g_t[MAXT];

static void out(const char *fmt, ...)
{
	va_list ap;
	char buf[1024];
	int n;
	if(g_fd < 0 || g_lines > 20000) return;
	va_start(ap, fmt);
	n = vsnprintf(buf, sizeof(buf), fmt, ap);
	va_end(ap);
	if(n <= 0) return;
	if(write(g_fd, buf, (size_t)n) < 0) { /* ignore */ }
	g_lines++;
	if(g_lines <= 60 || (g_lines % 8) == 0) fsync(g_fd);
}

static unsigned long peekuser(pid_t p, unsigned long off)
{
	errno = 0;
	return (unsigned long)ptrace(PTRACE_PEEKUSER, p, (void *)off, 0);
}

static int readmem(pid_t p, unsigned long addr, unsigned char *buf, int len)
{
	int i = 0;
	while(i < len) {
		long w;
		errno = 0;
		w = ptrace(PTRACE_PEEKDATA, p, (void *)(addr + (unsigned long)i), 0);
		if(errno) return i;
		memcpy(buf + i, &w, 4);
		i += 4;
	}
	return i;
}

static void readstr(pid_t p, unsigned long addr, char *dst, int max)
{
	int i;
	unsigned char c;
	for(i = 0; i < max - 1; i++) {
		if(readmem(p, addr + (unsigned long)i, &c, 1) != 1) break;
		dst[i] = (char)c;
		if(!c) return;
	}
	dst[i] = 0;
}

static void hexdump(const char *tag, pid_t p, unsigned long addr, int len)
{
	unsigned char b[DUMP];
	int got, i, j;
	char line[128];

	if(!addr) { out("%s (null)\n", tag); return; }
	got = readmem(p, addr, b, len > DUMP ? DUMP : len);
	if(got <= 0) { out("%s unreadable\n", tag); return; }
	for(i = 0; i < got; i += 16) {
		int n = snprintf(line, sizeof(line), "%s +%03x:", tag, i);
		for(j = 0; j < 16 && i + j < got; j++)
			n += snprintf(line + n, sizeof(line) - (size_t)n, " %02x", b[i + j]);
		snprintf(line + n, sizeof(line) - (size_t)n, "\n");
		out("%s", line);
	}
}

static const char *fdpath(int fd)
{
	int i;
	for(i = 0; i < g_nfd; i++) if(g_fds[i].fd == fd) return g_fds[i].path;
	return "?";
}

static void fdsave(int fd, const char *path)
{
	int i;
	if(fd < 0) return;
	for(i = 0; i < g_nfd; i++) if(g_fds[i].fd == fd) { snprintf(g_fds[i].path, sizeof(g_fds[i].path), "%s", path); return; }
	if(g_nfd < MAXFD) {
		g_fds[g_nfd].fd = fd;
		snprintf(g_fds[g_nfd].path, sizeof(g_fds[g_nfd].path), "%s", path);
		g_nfd++;
	}
}

static struct tstate *slot(pid_t p)
{
	int i;
	for(i = 0; i < MAXT; i++) if(g_t[i].valid && g_t[i].pid == p) return &g_t[i];
	for(i = 0; i < MAXT; i++) if(!g_t[i].valid) {
		memset(&g_t[i], 0, sizeof(g_t[i]));
		g_t[i].valid = 1; g_t[i].pid = p;
		return &g_t[i];
	}
	return &g_t[0];
}

static void on_alarm(int sig)
{
	(void)sig;
	g_stop = 1;
	if(g_child > 0) kill(g_child, SIGKILL);
}

int main(int argc, char **argv)
{
	const char *target = (argc > 1) ? argv[1] : "/mnt/UDISK/system/app.orig";
	const char *logp = (argc > 2) ? argv[2] : "/mnt/UDISK/system/retro/log/iotrace.txt";
	pid_t child;
	int st;
	unsigned long sanity;

	g_fd = open(logp, O_WRONLY | O_CREAT | O_TRUNC, 0644);
	if(g_fd < 0) return 1;
	out("==== iotrace start target=%s\n", target);

	child = fork();
	if(child == 0) {
		ptrace(PTRACE_TRACEME, 0, 0, 0);
		raise(SIGSTOP);
		execl(target, target, (char *)NULL);
		_exit(127);
	}
	g_child = child;
	if(child < 0) { out("fork failed\n"); return 1; }
	signal(SIGALRM, on_alarm);
	alarm(12);
	out("waiting for initial stop\n");
	waitpid(child, &st, 0);
	out("initial stop status=%x\n", (unsigned)st);
	ptrace(PTRACE_SETOPTIONS, child, 0, (void *)(long)PTRACE_O_TRACECLONE);
	ptrace(PTRACE_SYSCALL, child, 0, 0);

	/* one raw register sample, so we can tell whether our offsets are right */
	sanity = peekuser(child, OFF_R7);
	out("sanity r7=%lu r0=%lu r1=%lu r2=%lu pc=%lu\n", sanity,
	    peekuser(child, OFF_R0), peekuser(child, OFF_R1), peekuser(child, OFF_R2),
	    peekuser(child, OFF_PC));

	while(!g_stop) {
		pid_t p = waitpid(-1, &st, __WALL);
		struct tstate *t;
		int sig;

		if(p < 0) { if(errno == EINTR) continue; break; }
		if(WIFEXITED(st) || WIFSIGNALED(st)) {
			out("pid %d gone\n", (int)p);
			if(p == child) break;
			continue;
		}
		if(!WIFSTOPPED(st)) continue;
		sig = WSTOPSIG(st);

		if(sig != SIGTRAP && sig != (SIGTRAP | 0x80)) {
			if(sig == SIGSTOP || sig == SIGCONT) ptrace(PTRACE_SYSCALL, p, 0, 0);
			else ptrace(PTRACE_SYSCALL, p, 0, (void *)(long)sig);
			continue;
		}

		t = slot(p);
		if(!t->in) {
			t->in = 1;
			t->nr = peekuser(p, OFF_R7);
			t->a0 = peekuser(p, OFF_R0);
			t->a1 = peekuser(p, OFF_R1);
			t->a2 = peekuser(p, OFF_R2);
			if(t->nr == NR_OPEN) {
				readstr(p, t->a0, t->path, sizeof(t->path));
				out("open %s\n", t->path);
			} else if(t->nr == NR_OPENAT) {
				readstr(p, t->a1, t->path, sizeof(t->path));
				out("openat %s flags=%lu\n", t->path, t->a2);
			} else if(t->nr == NR_IOCTL) {
				out("ioctl fd=%lu(%s) cmd=%#lx arg=%#lx\n",
				    t->a0, fdpath((int)t->a0), t->a1, t->a2);
				hexdump("  arg", p, t->a2, DUMP);
			} else if(t->nr == NR_WRITE && t->a2 > 0 && t->a2 <= 64) {
				unsigned char b[64];
				int got = readmem(p, t->a1, b, (int)t->a2);
				int i, printable = 1;
				for(i = 0; i < got; i++) if(b[i] < 9 || b[i] > 126) { printable = 0; break; }
				if(got > 0 && printable) {
					b[got < 64 ? got : 63] = 0;
					out("write fd=%lu(%s) n=%lu \"%s\"\n",
					    t->a0, fdpath((int)t->a0), t->a2, (char *)b);
				}
			}
		} else {
			long ret = (long)peekuser(p, OFF_R0);
			t->in = 0;
			if(t->nr == NR_OPEN || t->nr == NR_OPENAT) {
				out("  -> fd=%ld (%s)\n", ret, t->path);
				fdsave((int)ret, t->path);
			} else if(t->nr == NR_IOCTL) {
				out("  -> ioctl ret=%ld\n", ret);
			}
		}
		ptrace(PTRACE_SYSCALL, p, 0, 0);
	}

	out("==== iotrace done lines=%d\n", g_lines);
	fsync(g_fd);
	close(g_fd);
	return 0;
}
