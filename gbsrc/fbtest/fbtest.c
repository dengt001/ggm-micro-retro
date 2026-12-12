/* fbtest: probe the panel without changing its mode.
 * stage log goes to stdout; each stage paints a distinct pattern. */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/fb.h>

static int fd;
static unsigned char *mem;
static struct fb_var_screeninfo vi;
static struct fb_fix_screeninfo fi;

static void vardump(const char *tag)
{
	memset(&vi, 0, sizeof(vi));
	if(ioctl(fd, FBIOGET_VSCREENINFO, &vi) < 0) { printf("%s GET_VAR errno=%d\n", tag, errno); return; }
	printf("%s var x=%u y=%u xv=%u yv=%u xo=%u yo=%u bpp=%u stride_v=%u\n",
		tag, vi.xres, vi.yres, vi.xres_virtual, vi.yres_virtual,
		vi.xoffset, vi.yoffset, vi.bits_per_pixel, vi.xres_virtual * vi.bits_per_pixel / 8);
}

static void upd(void)
{
	int u = open("/sys/kernel/screen_update/update", O_WRONLY);
	if(u >= 0) { if(write(u, "1\n", 2) < 0) {} close(u); }
}

static void fill_page(int page, unsigned rgb)
{
	int w = (int)vi.xres, h = (int)vi.yres;
	int stride = (int)fi.line_length;
	int y, x;
	for(y = 0; y < h; y++) {
		unsigned *row = (unsigned *)(mem + (size_t)(page * h + y) * stride);
		for(x = 0; x < w; x++) row[x] = rgb;
	}
}

static void border_page(int page)
{
	int w = (int)vi.xres, h = (int)vi.yres;
	int stride = (int)fi.line_length;
	int y, x;
	for(y = 0; y < h; y++) {
		unsigned *row = (unsigned *)(mem + (size_t)(page * h + y) * stride);
		for(x = 0; x < w; x++) {
			unsigned c = 0x00202020;
			if(x < 2 || y < 2 || x > w - 3 || y > h - 3) c = 0x00ffffff;
			if(abs(x - y) < 2) c = 0x0000ffff;
			row[x] = c;
		}
	}
}

static int pan(unsigned yoff)
{
	memset(&vi, 0, sizeof(vi));
	if(ioctl(fd, FBIOGET_VSCREENINFO, &vi) < 0) return -1;
	vi.yoffset = yoff;
	vi.activate = FB_ACTIVATE_NOW;
	if(ioctl(fd, FBIOPAN_DISPLAY, &vi) < 0) { printf("pan %u failed errno=%d\n", yoff, errno); return -1; }
	printf("pan -> %u ok\n", yoff);
	return 0;
}

int main(int argc, char **argv)
{
	int blank = (argc > 1 && strcmp(argv[1], "--blank") == 0);
	size_t maplen;

	fd = open("/dev/fb0", O_RDWR);
	if(fd < 0) { printf("open fb0 failed errno=%d\n", errno); return 1; }
	vardump("boot");
	if(ioctl(fd, FBIOGET_FSCREENINFO, &fi) < 0) { printf("GET_FIX errno=%d\n", errno); return 2; }
	printf("fix id=%s smem_len=%u line=%u accel=%u\n", fi.id, fi.smem_len, fi.line_length, fi.accel);

	if(blank) {
		if(ioctl(fd, FBIOBLANK, FB_BLANK_UNBLANK) < 0) printf("unblank failed errno=%d\n", errno);
		else printf("unblank ok\n");
	}

	maplen = (size_t)fi.line_length * (vi.yres_virtual ? vi.yres_virtual : vi.yres);
	mem = mmap(NULL, maplen, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
	if(mem == MAP_FAILED) { printf("mmap %zu failed errno=%d\n", maplen, errno); return 3; }
	printf("mmap %zu ok\n", maplen);

	/* stage 1: page0 red, page1 green, no pan */
	fill_page(0, 0x00ff0000);
	fill_page(1, 0x0000ff00);
	upd();
	printf("STAGE1 both pages painted (page0 red, page1 green) yoffset_present=%u\n", vi.yoffset);
	fflush(stdout);
	sleep(4);

	/* stage 2: pan to page0 */
	if(pan(0) == 0) { upd(); }
	printf("STAGE2 pan -> page0 = RED expected\n");
	fflush(stdout);
	sleep(4);

	/* stage 3: pan to page1 */
	if(pan(vi.yres) == 0) { upd(); }
	printf("STAGE3 pan -> page1 = GREEN expected\n");
	fflush(stdout);
	sleep(4);

	/* stage 4: border pattern on page0 */
	border_page(0);
	pan(0);
	upd();
	printf("STAGE4 page0 = border+diagonal\n");
	fflush(stdout);
	sleep(6);

	printf("done\n");
	return 0;
}
