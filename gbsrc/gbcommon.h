/* Game Gear Micro (F1C100s) shared helpers: framebuffer, 3x5 font, evdev input.
 * Static-only, include from a single TU each.
 */
#ifndef GBCOMMON_H
#define GBCOMMON_H

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <errno.h>
#include <time.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <linux/fb.h>
#include <linux/input.h>

/* ---------- config ---------- */
typedef struct {
	int xoff, yoff;      /* screen offset inside framebuffer */
	int scale;           /* percent, 100/125/150 */
	int flush;           /* write to /sys/kernel/screen_update/update each frame */
	int fps;             /* target fps */
	int pause_for_sega;  /* launcher: seconds to wait */
	char romdir[256];
	char cfgpath[256];
} cfg_t;

static cfg_t g_cfg = {
	-1, -1, 150, 1, 60, 3,
	"/mnt/UDISK/system/gb/roms",
	"/mnt/UDISK/system/gb/gb.cfg"
};

static int cfg_get_int(const char *key, int defv)
{
	FILE *f = fopen(g_cfg.cfgpath, "r");
	char line[256];
	int v = defv;
	if(!f) return defv;
	while(fgets(line, sizeof(line), f)) {
		char *eq = strchr(line, '=');
		size_t kl;
		if(!eq) continue;
		kl = (size_t)(eq - line);
		while(kl > 0 && (line[kl-1] == ' ' || line[kl-1] == '\t')) kl--;
		if(strlen(key) != kl || strncmp(line, key, kl) != 0) continue;
		v = atoi(eq + 1);
		break;
	}
	fclose(f);
	return v;
}

static void cfg_get_str(const char *key, char *out, size_t outsz, const char *defv)
{
	FILE *f = fopen(g_cfg.cfgpath, "r");
	char line[512];
	snprintf(out, outsz, "%s", defv);
	if(!f) return;
	while(fgets(line, sizeof(line), f)) {
		char *eq = strchr(line, '=');
		size_t kl, n;
		if(!eq) continue;
		kl = (size_t)(eq - line);
		while(kl > 0 && (line[kl-1] == ' ' || line[kl-1] == '\t')) kl--;
		if(strlen(key) != kl || strncmp(line, key, kl) != 0) continue;
		eq++;
		while(*eq == ' ') eq++;
		n = strlen(eq);
		while(n > 0 && (eq[n-1] == '\n' || eq[n-1] == '\r' || eq[n-1] == ' ')) n--;
		if(n >= outsz) n = outsz - 1;
		memcpy(out, eq, n);
		out[n] = 0;
		break;
	}
	fclose(f);
}

static void cfg_load(void)
{
	g_cfg.scale  = cfg_get_int("scale", g_cfg.scale);
	g_cfg.flush  = cfg_get_int("flush", g_cfg.flush);
	g_cfg.fps    = cfg_get_int("fps", g_cfg.fps);
	g_cfg.xoff   = cfg_get_int("xoff", -1);
	g_cfg.yoff   = cfg_get_int("yoff", -1);
	g_cfg.pause_for_sega = cfg_get_int("pause", g_cfg.pause_for_sega);
	cfg_get_str("romdir", g_cfg.romdir, sizeof(g_cfg.romdir), g_cfg.romdir);
	if(g_cfg.scale < 50) g_cfg.scale = 50;
	if(g_cfg.scale > 200) g_cfg.scale = 200;
	if(g_cfg.fps <= 0) g_cfg.fps = 60;
}

/* ---------- framebuffer ---------- */
typedef struct {
	int fd;
	unsigned char *mem;
	size_t maplen;
	int w, h, stride, bpp;
} fbdev_t;

static fbdev_t g_fb = { -1, NULL, 0, 0, 0, 0, 0 };

static int fb_open(fbdev_t *f, const char *path)
{
	struct fb_var_screeninfo vi;
	struct fb_fix_screeninfo fi;

	f->fd = open(path, O_RDWR);
	if(f->fd < 0) return -1;
	memset(&vi, 0, sizeof(vi));
	memset(&fi, 0, sizeof(fi));
	if(ioctl(f->fd, FBIOGET_VSCREENINFO, &vi) < 0) return -2;
	if(ioctl(f->fd, FBIOGET_FSCREENINFO, &fi) < 0) return -3;

	f->w = (int)vi.xres;
	f->h = (int)vi.yres;
	f->bpp = (int)vi.bits_per_pixel;
	f->stride = (int)(fi.line_length ? fi.line_length : (unsigned)(f->w * (f->bpp / 8)));
	f->maplen = (size_t)fi.smem_len;
	if(f->maplen < (size_t)f->stride * f->h)
		f->maplen = (size_t)f->stride * f->h;

	f->mem = mmap(NULL, f->maplen, PROT_READ | PROT_WRITE, MAP_SHARED, f->fd, 0);
	if(f->mem == MAP_FAILED) { f->mem = NULL; return -4; }
	return 0;
}

/* Force the panel framebuffer to the mode the stock app uses (256x238x32). */
static int fb_set_mode(fbdev_t *f, int want_w, int want_h)
{
	struct fb_var_screeninfo vi;
	if(f->fd < 0) return -1;
	memset(&vi, 0, sizeof(vi));
	if(ioctl(f->fd, FBIOGET_VSCREENINFO, &vi) < 0) return -2;
	if((int)vi.xres == want_w && (int)vi.yres == want_h && vi.bits_per_pixel == 32)
		return 1;
	vi.xres = (unsigned)want_w;
	vi.yres = (unsigned)want_h;
	vi.xres_virtual = (unsigned)want_w;
	vi.yres_virtual = (unsigned)want_h;
	vi.bits_per_pixel = 32;
	if(ioctl(f->fd, FBIOPUT_VSCREENINFO, &vi) < 0) return -3;
	return 0;
}

static inline void fb_put(fbdev_t *f, int x, int y, unsigned int rgb)
{
	if(x < 0 || y < 0 || x >= f->w || y >= f->h) return;
	if(f->bpp == 32) {
		unsigned int *p = (unsigned int *)(f->mem + (size_t)y * f->stride + (size_t)x * 4);
		*p = rgb & 0xffffffu;
	} else if(f->bpp == 16) {
		unsigned short *p = (unsigned short *)(f->mem + (size_t)y * f->stride + (size_t)x * 2);
		unsigned int r = (rgb >> 16) & 0xff, g = (rgb >> 8) & 0xff, b = rgb & 0xff;
		*p = (unsigned short)(((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3));
	}
}

static void fb_fill(fbdev_t *f, int x, int y, int w, int h, unsigned int rgb)
{
	int i, j;
	for(j = 0; j < h; j++)
		for(i = 0; i < w; i++)
			fb_put(f, x + i, y + j, rgb);
}

static void fb_clear(fbdev_t *f, unsigned int rgb)
{
	fb_fill(f, 0, 0, f->w, f->h, rgb);
}

static void display_flush(int enable)
{
	int fd;
	if(!enable || !g_cfg.flush) return;
	fd = open("/sys/kernel/screen_update/update", O_WRONLY);
	if(fd < 0) return;
	if(write(fd, "1\n", 2) < 0) { /* ignore */ }
	close(fd);
}

/* ---------- 3x5 font (rows of 3 bits, MSB-first within each row) ---------- */
/* glyph index: 0-9 digits, 10-35 A-Z, 36.. punctuation */
static const unsigned char g_font3x5[][5] = {
	{7,5,5,5,7}, /* 0 */
	{2,6,2,2,7}, /* 1 */
	{7,1,7,4,7}, /* 2 */
	{7,1,7,1,7}, /* 3 */
	{5,5,7,1,1}, /* 4 */
	{7,4,7,1,7}, /* 5 */
	{7,4,7,5,7}, /* 6 */
	{7,1,1,1,1}, /* 7 */
	{7,5,7,5,7}, /* 8 */
	{7,5,7,1,7}, /* 9 */
	{7,5,7,5,5}, /* A */
	{6,5,6,5,6}, /* B */
	{7,4,4,4,7}, /* C */
	{6,5,5,5,6}, /* D */
	{7,4,7,4,7}, /* E */
	{7,4,7,4,4}, /* F */
	{7,4,5,5,7}, /* G */
	{5,5,7,5,5}, /* H */
	{7,2,2,2,7}, /* I */
	{1,1,1,5,7}, /* J */
	{5,5,6,5,5}, /* K */
	{4,4,4,4,7}, /* L */
	{5,7,7,5,5}, /* M */
	{6,5,5,5,5}, /* N */
	{7,5,5,5,7}, /* O */
	{7,5,7,4,4}, /* P */
	{7,5,5,7,1}, /* Q */
	{7,5,7,6,5}, /* R */
	{7,4,7,1,7}, /* S */
	{7,2,2,2,2}, /* T */
	{5,5,5,5,7}, /* U */
	{5,5,5,5,2}, /* V */
	{5,5,7,7,5}, /* W */
	{5,5,2,5,5}, /* X */
	{5,5,2,2,2}, /* Y */
	{7,1,2,4,7}, /* Z */
	{0,0,0,0,0}, /* space */
	{0,0,0,0,2}, /* . */
	{0,0,7,0,0}, /* - */
	{0,0,0,0,7}, /* _ */
	{1,1,2,4,4}, /* / */
	{3,4,4,4,3}, /* ( */
	{6,1,1,1,6}, /* ) */
	{0,2,7,2,0}, /* + */
};

static int font_index(char c)
{
	if(c >= '0' && c <= '9') return c - '0';
	if(c >= 'A' && c <= 'Z') return 10 + (c - 'A');
	if(c >= 'a' && c <= 'z') return 10 + (c - 'a');
	if(c == ' ') return 36;
	if(c == '.') return 37;
	if(c == '-') return 38;
	if(c == '_') return 39;
	if(c == '/') return 40;
	if(c == '(') return 41;
	if(c == ')') return 42;
	if(c == '+') return 43;
	return 36;
}

/* draw text; returns x advance */
static int text_draw(fbdev_t *f, int x, int y, int sc, unsigned int rgb, const char *s)
{
	int cx = x;
	for(; *s; s++) {
		int gi = font_index(*s), r, c;
		for(r = 0; r < 5; r++) {
			unsigned char row = g_font3x5[gi][r];
			for(c = 0; c < 3; c++)
				if(row & (4 >> c))
					fb_fill(f, cx + c * sc, y + r * sc, sc, sc, rgb);
		}
		cx += 4 * sc;
	}
	return cx;
}

static int text_width(int sc, const char *s) { return (int)strlen(s) * 4 * sc - sc; }

/* ---------- input ---------- */
#define IN_A       0x01
#define IN_B       0x02
#define IN_SELECT  0x04
#define IN_START   0x08
#define IN_RIGHT   0x10
#define IN_LEFT    0x20
#define IN_UP      0x40
#define IN_DOWN    0x80

typedef struct {
	int fd;
	unsigned char state; /* current pressed bits */
	unsigned char press; /* rising edge this poll */
	unsigned char release;
	int lastcode, lastvalue;
} input_t;

static int input_open(input_t *in, const char *path)
{
	in->fd = open(path, O_RDONLY | O_NONBLOCK);
	in->state = in->press = in->release = 0;
	in->lastcode = -1;
	in->lastvalue = 0;
	return in->fd < 0 ? -1 : 0;
}

/* map evdev key code -> bit mask; 0 = unmapped */
static unsigned char key_to_bit(int code)
{
	switch(code) {
	case BTN_DPAD_UP: case KEY_UP:    return IN_UP;
	case BTN_DPAD_DOWN: case KEY_DOWN:  return IN_DOWN;
	case BTN_DPAD_LEFT: case KEY_LEFT:  return IN_LEFT;
	case BTN_DPAD_RIGHT: case KEY_RIGHT: return IN_RIGHT;
	case BTN_SOUTH: case KEY_Z: case KEY_ENTER: case KEY_SPACE: return IN_A;
	case BTN_EAST: case KEY_X: case KEY_LEFTCTRL: case KEY_ESC: return IN_B;
	case BTN_START: case KEY_1: case KEY_S: return IN_START;
	case BTN_SELECT: case KEY_RIGHTSHIFT: case KEY_BACKSPACE: case KEY_2: return IN_SELECT;
	default: return 0;
	}
}

static void input_poll(input_t *in)
{
	struct input_event ev;
	in->press = 0;
	in->release = 0;
	if(in->fd < 0) return;
	while(read(in->fd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
		unsigned char bit;
		if(ev.type != EV_KEY) continue;
		bit = key_to_bit(ev.code);
		in->lastcode = ev.code;
		in->lastvalue = ev.value;
		if(!bit) continue;
		if(ev.value == 1 || ev.value == 2) {
			if(!(in->state & bit) && ev.value == 1) in->press |= bit;
			in->state |= bit;
		} else if(ev.value == 0) {
			in->state &= (unsigned char)~bit;
			in->release |= bit;
		}
	}
}

static void input_log(input_t *in, const char *tag)
{
	FILE *f;
	if(in->lastcode < 0) return;
	f = fopen("/mnt/UDISK/system/gb/keylog.txt", "a");
	if(!f) return;
	fprintf(f, "%s code=%d value=%d\n", tag, in->lastcode, in->lastvalue);
	fclose(f);
	in->lastcode = -1;
}

#endif