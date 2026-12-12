/* sniff: let the stock SEGA app bring the panel up, then dump the live
 * disp layer configuration and fb state so we can replicate it exactly. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <signal.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <sys/wait.h>
#include <linux/fb.h>

static FILE *L;
static void lg(const char *fmt, ...)
{
	va_list ap;
	va_start(ap, fmt);
	vfprintf(L, fmt, ap);
	fputc('\n', L);
	fflush(L);
	fsync(fileno(L));
	va_end(ap);
}

static void hexdump(const char *tag, unsigned char *p, int n)
{
	int i, j;
	for(i = 0; i < n; i += 16) {
		char line[160]; int k = 0;
		k += snprintf(line + k, sizeof(line) - k, "%s +%03x:", tag, i);
		for(j = 0; j < 16 && i + j < n; j++)
			k += snprintf(line + k, sizeof(line) - k, " %02x", p[i + j]);
		lg("%s", line);
	}
}

struct req4 { unsigned a, b, c, d; };

int main(void)
{
	unsigned char buf[512];
	struct req4 r;
	struct fb_var_screeninfo vi;
	struct fb_fix_screeninfo fi;
	int fd, i, rc, layer;
	pid_t pid;

	L = fopen("/mnt/UDISK/system/retro/log/sniff.txt", "a");
	if(!L) L = fopen("/tmp/sniff.txt", "w");
	if(!L) return 1;
	lg("==== sniff start");

	pid = fork();
	if(pid == 0) {
		if(chdir("/mnt/UDISK/system") < 0) {}
		execl("/mnt/UDISK/system/app.orig", "app.orig", (char *)NULL);
		_exit(127);
	}
	lg("stock pid=%d", (int)pid);
	sleep(8);

	fd = open("/dev/disp", O_RDWR);
	lg("disp fd=%d errno=%d", fd, errno);
	if(fd >= 0) {
		for(layer = 0; layer < 4; layer++) {
			memset(buf, 0, sizeof(buf));
			r.a = 0; r.b = (unsigned)layer; r.c = (unsigned)(size_t)buf; r.d = 0;
			errno = 0;
			rc = ioctl(fd, 0x40, &r);
			lg("GET 0x40 layer=%d rc=%d errno=%d", layer, rc, errno);
			hexdump("cfg", buf, 160);
		}
		for(i = 0x0b; i <= 0x0d; i++) {
			memset(buf, 0, sizeof(buf));
			r.a = 0; r.b = 0; r.c = (unsigned)(size_t)buf; r.d = 0;
			errno = 0;
			rc = ioctl(fd, i, &r);
			lg("GET %#x rc=%d errno=%d", i, rc, errno);
			hexdump("q", buf, 64);
		}
		close(fd);
	}

	fd = open("/dev/fb0", O_RDWR);
	if(fd >= 0) {
		memset(&vi, 0, sizeof(vi));
		ioctl(fd, FBIOGET_VSCREENINFO, &vi);
		lg("var %ux%u virt %ux%u bpp %u yoff %u act %u",
		   vi.xres, vi.yres, vi.xres_virtual, vi.yres_virtual,
		   vi.bits_per_pixel, vi.yoffset, vi.activate);
		lg("var rgba %u/%u %u/%u %u/%u %u/%u",
		   vi.red.offset, vi.red.length, vi.green.offset, vi.green.length,
		   vi.blue.offset, vi.blue.length, vi.transp.offset, vi.transp.length);
		memset(&fi, 0, sizeof(fi));
		ioctl(fd, FBIOGET_FSCREENINFO, &fi);
		lg("fix smem_start=%#lx smem_len=%u line=%u type=%u visual=%u accel=%u",
		   fi.smem_start, fi.smem_len, fi.line_length, fi.type, fi.visual, fi.accel);
		close(fd);
	}

	{
		const char *paths[] = {
			"/sys/kernel/screen_update/update",
			"/sys/kernel/screen_update/lcdporch",
			"/sys/class/graphics/fb0/blank",
			"/sys/class/graphics/fb0/pan",
			"/sys/class/pwm/pwmchip0/pwm0/period",
			"/sys/class/pwm/pwmchip0/pwm0/duty_cycle",
			"/sys/class/pwm/pwmchip0/pwm0/enable",
		};
		for(i = 0; i < 7; i++) {
			char b[128]; int n, f2;
			f2 = open(paths[i], O_RDONLY);
			if(f2 < 0) { lg("sysfs %s: open fail", paths[i]); continue; }
			n = read(f2, b, sizeof(b) - 1);
			if(n < 0) n = 0;
			b[n] = 0;
			lg("sysfs %s = %s", paths[i], b);
			close(f2);
		}
	}

	lg("killing stock");
	kill(pid, SIGKILL);
	waitpid(pid, NULL, 0);
	lg("==== sniff done, handing over to menu");
	fclose(L);
	if(chdir("/mnt/UDISK/system") < 0) {}
	execl("/mnt/UDISK/system/retro/menulauncher_arm", "menulauncher_arm", (char *)NULL);
	return 127;
}
