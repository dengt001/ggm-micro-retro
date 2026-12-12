/* lcdprobe: try the plausible framebuffer configurations, paint a solid colour
 * in each, so a human can say which one actually reaches the glass. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/fb.h>

static FILE *g_log;

static void lg(const char *fmt, ...)
{
	va_list ap;
	va_start(ap, fmt);
	vfprintf(g_log, fmt, ap);
	fputc('\n', g_log);
	fflush(g_log);
	va_end(ap);
}

static void kick(void)
{
	static const char *pay[] = { "1\n", "1", "0\n", "2\n" };
	static int k = 0;
	const char *v = pay[k++ & 3];
	int fd = open("/sys/kernel/screen_update/update", O_WRONLY);
	if(fd >= 0) { if(write(fd, v, strlen(v)) < 0) {} close(fd); }
}

static void backlight(void)
{
	const char *names[] = { "period", "duty_cycle", "enable" };
	const char *vals[] = { "200000", "200000", "1" };
	char p[128];
	int i;
	if(access("/sys/class/pwm/pwmchip0/pwm0", F_OK) != 0) {
		int fd = open("/sys/class/pwm/pwmchip0/export", O_WRONLY);
		if(fd >= 0) { if(write(fd, "0", 1) < 0) {} close(fd); }
		usleep(120000);
	}
	for(i = 0; i < 3; i++) {
		int fd;
		snprintf(p, sizeof(p), "/sys/class/pwm/pwmchip0/pwm0/%s", names[i]);
		fd = open(p, O_WRONLY);
		if(fd >= 0) { if(write(fd, vals[i], strlen(vals[i])) < 0) {} close(fd); }
	}
	lg("backlight set");
}

struct dispcfg {
	unsigned f00;
	unsigned char f04, pad05;
	unsigned short f06;
	unsigned f08, f0c, f10, f14, f18;
	unsigned pad[4];
	unsigned f28, f2c, f30;
	unsigned pad2[7];
	unsigned f50, f54, f58, f5c;
	unsigned pad3[8];
};

struct dispreq { unsigned screen, layer, cfg, extra; };

static void disp_init(void)
{
	struct dispcfg c;
	struct dispreq r;
	int fd, i, rc;

	memset(&c, 0, sizeof(c));
	c.f00 = 4; c.f04 = 1; c.f06 = 0xff01; c.f10 = 0x26;
	c.f14 = 240; c.f18 = 180; c.f28 = 256; c.f2c = 238;
	c.f30 = 4; c.f58 = 240; c.f5c = 180;

	fd = open("/dev/disp", O_RDWR);
	if(fd < 0) { lg("disp open fail %d", errno); return; }
	r.screen = 0; r.layer = 3; r.cfg = (unsigned)(size_t)&c; r.extra = 0;
	lg("disp 43 rc=%d e=%d", ioctl(fd, 0x43, &r), errno);
	lg("disp 42 rc=%d e=%d", ioctl(fd, 0x42, &r), errno);
	for(i = 0; i < 3; i++) {
		r.layer = i;
		rc = ioctl(fd, 0x40, &r); lg("disp 40/%d rc=%d e=%d", i, rc, errno);
		rc = ioctl(fd, 0x41, &r); lg("disp 41/%d rc=%d e=%d", i, rc, errno);
	}
	close(fd);
}

static void phase(const char *name, int put_w, int put_h, unsigned slot_off, unsigned colour)
{
	struct fb_var_screeninfo vi;
	struct fb_fix_screeninfo fi;
	unsigned char *m;
	size_t maplen, i, n;
	unsigned *p;
	int fd = open("/dev/fb0", O_RDWR);

	lg("=== phase %s put=%dx%d slot=%u colour=%06x", name, put_w, put_h, slot_off, colour);
	if(fd < 0) { lg("fb open fail %d", errno); return; }
	memset(&vi, 0, sizeof(vi));
	ioctl(fd, FBIOGET_VSCREENINFO, &vi);
	lg("var before %ux%u virt %ux%u bpp %u yoff %u",
	   vi.xres, vi.yres, vi.xres_virtual, vi.yres_virtual, vi.bits_per_pixel, vi.yoffset);
	if(put_w && (vi.xres != (unsigned)put_w || vi.yres != (unsigned)put_h)) {
		vi.xres = put_w; vi.yres = put_h;
		vi.xres_virtual = put_w; vi.yres_virtual = put_h;
		vi.bits_per_pixel = 32;
		if(ioctl(fd, FBIOPUT_VSCREENINFO, &vi) < 0) lg("PUT fail %d", errno);
		else lg("PUT ok");
		memset(&vi, 0, sizeof(vi));
		ioctl(fd, FBIOGET_VSCREENINFO, &vi);
		lg("var after %ux%u virt %ux%u yoff %u",
		   vi.xres, vi.yres, vi.xres_virtual, vi.yres_virtual, vi.yoffset);
	}
	if(ioctl(fd, FBIOGET_FSCREENINFO, &fi) < 0) { lg("fix fail %d", errno); close(fd); return; }
	lg("fix line=%u smem=%u", fi.line_length, fi.smem_len);
	maplen = fi.smem_len ? fi.smem_len : 460800;
	if(maplen < 460800) maplen = 460800;
	m = mmap(NULL, maplen, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	if(m == MAP_FAILED) { lg("mmap fail %d", errno); close(fd); return; }
	memset(m, 0, maplen);
	p = (unsigned *)(m + slot_off);
	n = (maplen - slot_off) / 4;
	if(n > 240u * 240u) n = 240u * 240u;
	for(i = 0; i < n; i++) p[i] = colour;
	kick();
	lg("painted %u px at +%u", (unsigned)n, slot_off);
	munmap(m, maplen);
	close(fd);
	sleep(3);
}

int main(int argc, char **argv)
{
	const char *root = (argc > 1) ? argv[1] : "/mnt/UDISK/system/retro";
	char lp[300];

	snprintf(lp, sizeof(lp), "%s/log/lcdprobe.txt", root);
	g_log = fopen(lp, "a");
	if(!g_log) g_log = fopen("/tmp/lcdprobe.txt", "w");
	if(!g_log) return 1;
	lg("---- lcdprobe start root=%s", root);
	backlight();
	disp_init();

	phase("A_native_slot0",  0,   0,   0,      0x00FFFFFF);
	phase("B_native_slot1",  0,   0,   230400, 0x00FFFF00);
	phase("C_256x238_slot0", 256, 238, 0,      0x00FF0000);
	phase("D_256x238_slot1", 256, 238, 217088, 0x0000FF00);
	phase("E_240x240_slot0", 240, 240, 0,      0x000000FF);

	lg("---- lcdprobe done");
	fclose(g_log);
	return 0;
}
