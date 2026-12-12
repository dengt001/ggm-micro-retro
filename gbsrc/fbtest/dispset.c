/* dispset: replicate the stock app's display bring-up, then paint the panel.
 *
 * The stock SEGA app does, in this order:
 *   ioctl(fb0, FBIOGET_VSCREENINFO)
 *   ioctl(fb0, FBIOPUT_VSCREENINFO) with xres=256 yres=238 (virtual same)
 *   ioctl(fb0, FBIOGET_VSCREENINFO)
 *   ioctl(fb0, FBIOGET_FSCREENINFO)
 *   mmap(0, 256*238*4, RW, SHARED, fb0, 0)
 *   ioctl(disp, 0x43, {0, 3, &cfg, 0})
 *   ioctl(disp, 0x42, {0, 3, &cfg, 0})
 *   for layer in 0..2: ioctl(disp, 0x40, {0, layer, &cfg, 0});
 *                      ioctl(disp, 0x41, {0, layer, &cfg, 0});
 * then draws and pokes /sys/kernel/screen_update/update.
 *
 * usage: dispset [variant]   variant = app | enable | config | bright | white
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/fb.h>

static int fbfd = -1, dispfd = -1;
static unsigned char *mem;
static int W, H, STRIDE;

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

static int dcmd(unsigned cmd, unsigned screen, unsigned layer, struct dispcfg *c)
{
	struct dispreq r;
	int rc;
	r.screen = screen; r.layer = layer; r.cfg = (unsigned)(size_t)c; r.extra = 0;
	errno = 0;
	rc = ioctl(dispfd, cmd, &r);
	printf("  disp cmd %#04x layer=%u rc=%d errno=%d\n", cmd, layer, rc, errno);
	fflush(stdout);
	return rc;
}

static void upd(void)
{
	int u = open("/sys/kernel/screen_update/update", O_WRONLY);
	if(u >= 0) { if(write(u, "1", 1) < 0) {} close(u); }
}

static void paint(unsigned rgb, int border)
{
	int x, y;
	for(y = 0; y < H; y++) {
		unsigned *row = (unsigned *)(mem + (size_t)y * STRIDE);
		for(x = 0; x < W; x++) {
			unsigned c = rgb;
			if(border && (x < 3 || y < 3 || x >= W - 3 || y >= H - 3)) c = 0x0000ff00;
			row[x] = c;
		}
	}
	upd();
}

int main(int argc, char **argv)
{
	const char *v = argc > 1 ? argv[1] : "app";
	struct fb_var_screeninfo vi;
	struct fb_fix_screeninfo fi;
	struct dispcfg cfg;
	size_t len;
	int i;

	fbfd = open("/dev/fb0", O_RDWR);
	if(fbfd < 0) { printf("fb0 open failed\n"); return 1; }
	memset(&vi, 0, sizeof(vi));
	ioctl(fbfd, FBIOGET_VSCREENINFO, &vi);
	printf("var before %ux%u virt %ux%u bpp %u\n", vi.xres, vi.yres, vi.xres_virtual, vi.yres_virtual, vi.bits_per_pixel);

	vi.xres = 256; vi.yres = 238;
	vi.xres_virtual = 256; vi.yres_virtual = 238;
	if(ioctl(fbfd, FBIOPUT_VSCREENINFO, &vi) < 0) printf("PUT_VAR failed errno=%d\n", errno);
	memset(&vi, 0, sizeof(vi));
	ioctl(fbfd, FBIOGET_VSCREENINFO, &vi);
	printf("var after  %ux%u virt %ux%u bpp %u\n", vi.xres, vi.yres, vi.xres_virtual, vi.yres_virtual, vi.bits_per_pixel);
	memset(&fi, 0, sizeof(fi));
	ioctl(fbfd, FBIOGET_FSCREENINFO, &fi);
	printf("fix line=%u smem=%u\n", fi.line_length, fi.smem_len);

	W = (int)vi.xres; H = (int)vi.yres; STRIDE = (int)fi.line_length;
	len = (size_t)STRIDE * H;
	mem = mmap(NULL, len, PROT_READ | PROT_WRITE, MAP_SHARED, fbfd, 0);
	if(mem == MAP_FAILED) { printf("mmap failed errno=%d\n", errno); return 2; }
	printf("mmap %zu ok\n", len);

	dispfd = open("/dev/disp", O_RDWR);
	printf("disp fd=%d errno=%d\n", dispfd, errno);

	memset(&cfg, 0, sizeof(cfg));
	cfg.f00 = 4;
	cfg.f04 = 1;
	cfg.f06 = 0xff01;
	cfg.f10 = 0x26;
	cfg.f14 = 240;
	cfg.f18 = 180;
	cfg.f28 = 256;
	cfg.f2c = 238;
	cfg.f30 = 4;
	cfg.f58 = 240;
	cfg.f5c = 180;

	if(!strcmp(v, "app") || !strcmp(v, "config")) {
		dcmd(0x43, 0, 3, &cfg);
		dcmd(0x42, 0, 3, &cfg);
	}
	if(!strcmp(v, "app") || !strcmp(v, "enable")) {
		for(i = 0; i < 3; i++) {
			dcmd(0x40, 0, (unsigned)i, &cfg);
			dcmd(0x41, 0, (unsigned)i, &cfg);
		}
	}

	paint(0x00ffffff, 1);
	printf("painted white %dx%d\n", W, H);
	fflush(stdout);
	sleep(20);
	printf("done\n");
	return 0;
}
