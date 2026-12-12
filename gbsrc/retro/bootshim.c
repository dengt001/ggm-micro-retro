/*
 * bootshim.c - display bring-up shim for the Game Gear Micro.
 *
 * The stock SEGA app is the only program known to reliably light this panel
 * from a cold boot. Rather than keep guessing at its init sequence, we let it
 * run just long enough to configure the LCD, then kill it and hand the panel
 * to our own menu. Resource-wise this is clean: SIGKILL closes every fd it
 * holds (fb0, /dev/disp, audio, input) before we take over.
 *
 * Skip the stock stage entirely by creating /mnt/UDISK/system/retro/nostock.
 */
#include <stdio.h>
#include <stdarg.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <time.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <linux/fb.h>

#define STOCK   "/mnt/UDISK/system/app.orig"
#define MENU    "/mnt/UDISK/system/retro/menulauncher_arm"
#define ROOT    "/mnt/UDISK/system/retro"
#define LOGF    ROOT "/log/boot.txt"
#define FLAG_NO ROOT "/nostock"

static int g_log = -1;

static void lg(const char *fmt, ...)
{
	va_list ap;
	char b[512];
	int n;
	if(g_log < 0) return;
	va_start(ap, fmt);
	n = vsnprintf(b, sizeof(b), fmt, ap);
	va_end(ap);
	if(n > 0) {
		if(write(g_log, b, (size_t)n) < 0) { /* ignore */ }
		fsync(g_log);
	}
}

static void msleep(int ms)
{
	struct timespec ts;
	ts.tv_sec = ms / 1000;
	ts.tv_nsec = (long)(ms % 1000) * 1000000L;
	nanosleep(&ts, NULL);
}

/* true once the stock app has switched fb0 into its own 256x238 mode, which
   is the point at which the panel is known to be driven */
static int panel_ready(void)
{
	struct fb_var_screeninfo vi;
	int fd, ok = 0;
	fd = open("/dev/fb0", O_RDONLY);
	if(fd < 0) return 0;
	memset(&vi, 0, sizeof(vi));
	if(ioctl(fd, FBIOGET_VSCREENINFO, &vi) == 0) {
		if(vi.xres == 256 && vi.yres == 238) ok = 1;
	}
	close(fd);
	return ok;
}

int main(int argc, char **argv)
{
	pid_t kid;
	int waited, st, i;

	g_log = open(LOGF, O_WRONLY | O_CREAT | O_APPEND, 0644);

	if(access(FLAG_NO, F_OK) == 0) {
		lg("boot: nostock flag, skipping stock stage\n");
		goto menu;
	}
	if(access(STOCK, X_OK) != 0) {
		lg("boot: %s missing, skipping stock stage\n", STOCK);
		goto menu;
	}

	lg("boot: starting stock for panel init\n");
	kid = fork();
	if(kid == 0) {
		int fd;
		if(chdir("/mnt/UDISK/system") < 0) { /* ignore */ }
		/* keep the stock app quiet on our console */
		fd = open("/dev/null", O_WRONLY);
		if(fd >= 0) { dup2(fd, 1); dup2(fd, 2); close(fd); }
		execl(STOCK, "app.orig", (char *)NULL);
		_exit(127);
	}
	if(kid < 0) {
		lg("boot: fork failed errno=%d\n", errno);
		goto menu;
	}

	/* wait for the mode switch, but never stall the boot for long */
	waited = 0;
	for(i = 0; i < 150; i++) {
		pid_t r = waitpid(kid, &st, WNOHANG);
		if(r == kid) {
			lg("boot: stock exited early status=%x after %dms\n", (unsigned)st, waited);
			kid = -1;
			break;
		}
		if(panel_ready()) {
			lg("boot: stock took over panel after %dms\n", waited);
			break;
		}
		msleep(100);
		waited += 100;
	}
	if(kid > 0 && !panel_ready())
		lg("boot: panel never reported 256x238, continuing anyway (%dms)\n", waited);

	/* let it paint a frame or two so the LCD is definitely live */
	msleep(900);

	if(kid > 0) {
		lg("boot: killing stock\n");
		kill(kid, SIGKILL);
		waitpid(kid, &st, 0);
		/* give the driver a moment to release fb0/disp/audio */
		msleep(400);
	}

	/* Optional one-boot self test: /retro/selftest makes us run the emulator
	   cores right here, right after the stock app has been killed and before
	   the menu starts. It answers the question "does a core work in the exact
	   environment the menu provides?" without needing the user to press keys. */
	if(access(ROOT "/selftest", F_OK) == 0) {
		static const struct { const char *core; const char *rom; } t[] = {
			{ ROOT "/gbapp_arm", ROOT "/roms/gb/gb_kirby.gb.gz" },
			{ ROOT "/nesapp_arm", ROOT "/roms/fc/fc_bubble.nes.gz" },
		};
		char *const envp[] = { NULL };
		int ti;
		for(ti = 0; ti < 2; ti++) {
			pid_t tp;
			int tst = 0;
			lg("selftest: starting %s\n", t[ti].core);
			tp = fork();
			if(tp == 0) {
				int fd = open(ROOT "/log/selftest.txt", O_WRONLY | O_CREAT | O_APPEND, 0644);
				if(fd >= 0) { dup2(fd, 1); dup2(fd, 2); close(fd); }
				if(chdir("/mnt/UDISK/system") < 0) { /* ignore */ }
				execl(t[ti].core, t[ti].core, t[ti].rom, "--frames", "20",
				      "--sysdir", ROOT, (char *)NULL);
				_exit(127);
			}
			if(tp > 0) {
				waitpid(tp, &tst, 0);
				if(WIFSIGNALED(tst))
					lg("selftest: %s killed by signal %d\n", t[ti].core, WTERMSIG(tst));
				else
					lg("selftest: %s exit %d\n", t[ti].core, WEXITSTATUS(tst));
			}
			msleep(300);
		}
		lg("selftest: done\n");
	}

menu:
	lg("boot: handing over to menu\n");
	if(g_log >= 0) { fsync(g_log); close(g_log); g_log = -1; }
	if(chdir("/mnt/UDISK/system") < 0) { /* ignore */ }
	execl(MENU, "menulauncher_arm", (char *)NULL);
	return 127;
}