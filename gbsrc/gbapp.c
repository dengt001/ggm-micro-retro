/* gbapp - Game Boy / Game Boy Color player for SEGA Game Gear Micro CFW (F1C100s)
 * Emulation core: Peanut-GB (MIT, deltabeard/Mahyar Koshkouei)
 * Frontend: framebuffer + evdev, static musl build, no floating point.
 */
#define ENABLE_SOUND 0
#define ENABLE_LCD 1
#include "peanut_gb.h"

#include "gbcommon.h"

#include <dirent.h>
#include <signal.h>
#include <sys/stat.h>

#define MAX_ROMS 64
#define LCD_W 160
#define LCD_H 144

struct priv_t {
	unsigned char *rom;
	size_t rom_size;
	unsigned char *cart_ram;
};

static struct priv_t g_priv;
static struct gb_s g_gb;
static unsigned char g_shade[LCD_H][LCD_W];
static char g_rompath[512];
static char g_savepath[512];
static int g_savedirty = 0;
static unsigned char g_joy = 0;

/* ---------- DMG palette ---------- */
static unsigned int g_pal[4] = { 0x9BBC0F, 0x8BAC0F, 0x306230, 0x0F380F };

/* ---------- Peanut-GB callbacks ---------- */
static uint8_t cb_rom_read(struct gb_s *gb, const uint_fast32_t addr)
{
	struct priv_t *p = gb->direct.priv;
	if(addr >= p->rom_size) return 0xFF;
	return p->rom[addr];
}

static uint8_t cb_cart_ram_read(struct gb_s *gb, const uint_fast32_t addr)
{
	struct priv_t *p = gb->direct.priv;
	if(addr >= 32u * 1024u) return 0xFF;
	return p->cart_ram[addr];
}

static void cb_cart_ram_write(struct gb_s *gb, const uint_fast32_t addr, const uint8_t val)
{
	struct priv_t *p = gb->direct.priv;
	if(addr >= 32u * 1024u) return;
	if(p->cart_ram[addr] != val) g_savedirty = 1;
	p->cart_ram[addr] = val;
}

static void cb_error(struct gb_s *gb, const enum gb_error_e gb_err, const uint16_t val)
{
	FILE *f = fopen("/mnt/UDISK/system/gb/log.txt", "a");
	if(f) {
		fprintf(f, "gb error %d val=%04X\n", (int)gb_err, val);
		fclose(f);
	}
	(void)gb;
}

static void cb_lcd_draw_line(struct gb_s *gb, const uint8_t *pixels, const uint_fast8_t line)
{
	int x;
	(void)gb;
	if(line >= LCD_H) return;
	for(x = 0; x < LCD_W; x++) g_shade[line][x] = (unsigned char)(pixels[x] & 3);
}

/* ---------- render ---------- */
static int g_dw, g_dh, g_x0, g_y0;
static int g_xmap[LCD_W * 2];
static int g_ymap[LCD_H * 2];
static unsigned short g_linebuf[LCD_W * 2];

static void render_setup(fbdev_t *f)
{
	int i, sw, sh;
	sw = LCD_W * g_cfg.scale / 100;
	sh = LCD_H * g_cfg.scale / 100;
	if(sw > f->w) sw = f->w;
	if(sh > f->h) sh = f->h;
	g_dw = sw;
	g_dh = sh;
	for(i = 0; i < sw; i++) g_xmap[i] = i * LCD_W / sw;
	for(i = 0; i < sh; i++) g_ymap[i] = i * LCD_H / sh;
	g_x0 = (g_cfg.xoff >= 0) ? g_cfg.xoff : (f->w - sw) / 2;
	g_y0 = (g_cfg.yoff >= 0) ? g_cfg.yoff : (f->h - sh) / 2;
}

static void render_blit(fbdev_t *f)
{
	int y, x;
	unsigned int *dst;
	for(y = 0; y < g_dh; y++) {
		const unsigned char *src = g_shade[g_ymap[y]];
		int yy = g_y0 + y;
		if(yy < 0 || yy >= f->h) continue;
		if(f->bpp != 32) {
			for(x = 0; x < g_dw; x++)
				fb_put(f, g_x0 + x, yy, g_pal[src[g_xmap[x]]]);
			continue;
		}
		dst = (unsigned int *)(f->mem + (size_t)yy * f->stride);
		if(g_x0 >= 0) dst += g_x0;
		for(x = 0; x < g_dw; x++)
			dst[x] = g_pal[src[g_xmap[x]]];
	}
}

/* ---------- rom list ---------- */
static char g_names[MAX_ROMS][64];
static char g_paths[MAX_ROMS][512];
static char g_titles[MAX_ROMS][24];
static int g_romcount = 0;

/* read ASCII title from ROM header 0x134..0x143, fall back to file name */
static void read_rom_title(const char *path, char *out, size_t outsz)
{
	unsigned char hdr[0x150];
	FILE *f = fopen(path, "rb");
	size_t o = 0;
	int i;
	memset(out, 0, outsz);
	if(!f) return;
	if(fread(hdr, 1, sizeof(hdr), f) != sizeof(hdr)) { fclose(f); return; }
	fclose(f);
	for(i = 0x134; i < 0x143 && o + 1 < outsz; i++) {
		unsigned char c = hdr[i];
		if(c == 0) break;
		if(c >= 'a' && c <= 'z') c = (unsigned char)(c - 32);
		if(c >= 'A' && c <= 'Z') { out[o++] = (char)c; continue; }
		if(c >= '0' && c <= '9') { out[o++] = (char)c; continue; }
		if(c == ' ') { out[o++] = ' '; continue; }
		if(c == '-' || c == '.' || c == '_' || c == '/' || c == '+' || c == '(' || c == ')')
			out[o++] = (char)c;
	}
	out[o] = 0;
}

static int is_rom_ext(const char *n)
{
	size_t l = strlen(n);
	if(l < 4) return 0;
	if(!strcasecmp(n + l - 3, ".gb")) return 1;
	if(!strcasecmp(n + l - 4, ".gbc")) return 1;
	if(!strcasecmp(n + l - 4, ".zip")) return 0;
	return 0;
}

static int cmp_str(const void *a, const void *b)
{
	return strcmp((const char *)a, (const char *)b);
}

static void scan_roms(void)
{
	DIR *d = opendir(g_cfg.romdir);
	struct dirent *e;
	char sorted[MAX_ROMS][64];
	int i, j;
	g_romcount = 0;
	if(!d) return;
	while((e = readdir(d)) != NULL && g_romcount < MAX_ROMS) {
		if(e->d_name[0] == '.') continue;
		if(!is_rom_ext(e->d_name)) continue;
		snprintf(sorted[g_romcount], 64, "%s", e->d_name);
		g_romcount++;
	}
	closedir(d);
	qsort(sorted, (size_t)g_romcount, 64, cmp_str);
	for(i = 0; i < g_romcount; i++) {
		snprintf(g_names[i], 64, "%s", sorted[i]);
		snprintf(g_paths[i], 512, "%s/%s", g_cfg.romdir, sorted[i]);
		read_rom_title(g_paths[i], g_titles[i], sizeof(g_titles[i]));
		(void)j;
	}
}

/* shorten name for menu: drop extension, uppercase, keep 14 chars */
static void short_name(const char *in, char *out, size_t outsz)
{
	size_t n = strlen(in), i, o = 0;
	while(n > 0 && in[n-1] != '.') n--;
	if(n > 0) n--;
	for(i = 0; i < n && o + 1 < outsz && o < 15; i++) {
		char c = in[i];
		if(c == ' ' || c == '_') { out[o++] = ' '; continue; }
		if(c >= 'a' && c <= 'z') c = (char)(c - 32);
		out[o++] = c;
	}
	out[o] = 0;
}

static void draw_menu(fbdev_t *f, int sel, int scroll, const char *msg)
{
	int row, rows = (g_dh > 0) ? (g_dh - 26) / 14 : 12;
	char buf[32];
	fb_clear(f, 0x101820);
	text_draw(f, 8, 6, 3, 0x60D0FF, "GB/GBC PLAYER");
	snprintf(buf, sizeof(buf), "%d ROMS", g_romcount);
	text_draw(f, f->w - text_width(2, buf) - 8, 8, 2, 0x808080, buf);
	fb_fill(f, 0, 24, f->w, 1, 0x304050);
	if(g_romcount == 0) {
		text_draw(f, 12, 60, 2, 0xFFFFFF, "NO ROM FOUND");
		text_draw(f, 12, 80, 2, 0x808080, "PUT .GB IN GB/ROMS");
	} else {
		for(row = 0; row < rows && scroll + row < g_romcount; row++) {
			int idx = scroll + row;
			int y = 30 + row * 14;
			char nm[24];
			char num[8];
			snprintf(num, sizeof(num), "%02d", idx + 1);
			if(g_titles[idx][0]) snprintf(nm, sizeof(nm), "%s", g_titles[idx]);
			else short_name(g_names[idx], nm, sizeof(nm));
			if(idx == sel) {
				fb_fill(f, 4, y - 2, f->w - 8, 13, 0x2050A0);
				text_draw(f, 8, y, 2, 0x80E0FF, num);
				text_draw(f, 30, y, 2, 0xFFFFFF, nm);
			} else {
				text_draw(f, 8, y, 2, 0x506070, num);
				text_draw(f, 30, y, 2, 0xB0B0B0, nm);
			}
		}
	}
	if(msg && msg[0]) text_draw(f, 8, f->h - 14, 2, 0xFFD040, msg);
	else text_draw(f, 8, f->h - 14, 2, 0x6090B0, "UP/DN SEL  START=GO");
	display_flush(1);
}

/* ---------- save ---------- */
static void save_cart_ram(void)
{
	FILE *f;
	if(!g_savedirty || !g_savepath[0]) return;
	f = fopen(g_savepath, "wb");
	if(!f) return;
	fwrite(g_priv.cart_ram, 1, 32 * 1024, f);
	fclose(f);
	g_savedirty = 0;
}

static void load_cart_ram(void)
{
	FILE *f = fopen(g_savepath, "rb");
	if(!f) return;
	memset(g_priv.cart_ram, 0xFF, 32 * 1024);
	fread(g_priv.cart_ram, 1, 32 * 1024, f);
	fclose(f);
}

/* ---------- main run ---------- */
static double now_ms(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1000000.0;
}

static void log_str(const char *s)
{
	FILE *f = fopen("/mnt/UDISK/system/gb/log.txt", "a");
	if(!f) return;
	fprintf(f, "%s\n", s);
	fclose(f);
}

static int run_game(fbdev_t *f, input_t *in, int idx)
{
	FILE *rf;
	size_t sz;
	char title[20];
	double frame_ms, t0, acc, last_save;
	int frame_skip = 0, running = 1, t;
	unsigned long frames = 0;
	char logbuf[256];

	snprintf(g_rompath, sizeof(g_rompath), "%s", g_paths[idx]);
	rf = fopen(g_rompath, "rb");
	if(!rf) return 1;
	fseek(rf, 0, SEEK_END);
	sz = (size_t)ftell(rf);
	fseek(rf, 0, SEEK_SET);
	if(sz < 0x150 || sz > 8u * 1024u * 1024u) { fclose(rf); return 2; }
	g_priv.rom = (unsigned char *)malloc(sz);
	g_priv.rom_size = sz;
	if(!g_priv.rom) { fclose(rf); return 3; }
	if(fread(g_priv.rom, 1, sz, rf) != sz) { fclose(rf); free(g_priv.rom); g_priv.rom = NULL; return 4; }
	fclose(rf);

	if(!g_priv.cart_ram) g_priv.cart_ram = (unsigned char *)malloc(32 * 1024);
	if(!g_priv.cart_ram) { free(g_priv.rom); g_priv.rom = NULL; return 3; }
	memset(g_priv.cart_ram, 0xFF, 32 * 1024);

	snprintf(g_savepath, sizeof(g_savepath), "/mnt/UDISK/system/gb/save/%s.sav", g_names[idx]);
	{
		char *dot = strrchr(g_savepath, '.');
		if(dot) *dot = 0;
		if(strlen(g_savepath) < sizeof(g_savepath) - 4) strcat(g_savepath, ".sav");
		/* ensure dot: keep as rom name + .sav */
		snprintf(g_savepath, sizeof(g_savepath), "/mnt/UDISK/system/gb/save/%.*s.sav",
			 (int)strcspn(g_names[idx], "."), g_names[idx]);
	}
	load_cart_ram();
	g_savedirty = 0;

	if(gb_init(&g_gb, cb_rom_read, cb_cart_ram_read, cb_cart_ram_write, cb_error, &g_priv) != GB_INIT_NO_ERROR) {
		free(g_priv.rom); g_priv.rom = NULL;
		return 5;
	}
	gb_init_lcd(&g_gb, cb_lcd_draw_line);

	gb_get_rom_name(&g_gb, title);
	snprintf(logbuf, sizeof(logbuf), "start %s size=%u title=%s cgb=%d",
		 g_rompath, (unsigned)sz, title, (int)g_gb.mbc);
	log_str(logbuf);

	/* reset render mappings */
	memset(g_shade, 0, sizeof(g_shade));
	g_dw = LCD_W * g_cfg.scale / 100;
	g_dh = LCD_H * g_cfg.scale / 100;
	render_setup(f);

	frame_ms = 1000.0 / (double)g_cfg.fps;
	t0 = now_ms();
	acc = t0;
	last_save = t0;

	while(running) {
		double tnow;
		input_poll(in);
		input_log(in, "key");
		g_joy = in->state;
		if(in->state & IN_SELECT) {
			if(in->state & IN_START) running = 0;
		}
		if((in->release & IN_SELECT) && (in->state & IN_START)) running = 0;

		tnow = now_ms();
		if(tnow - acc >= frame_ms) {
			int skip = frame_skip;
			g_gb.direct.joypad = 0;
			if(g_joy & IN_A)      g_gb.direct.joypad |= JOYPAD_A;
			if(g_joy & IN_B)      g_gb.direct.joypad |= JOYPAD_B;
			if(g_joy & IN_START)  g_gb.direct.joypad |= JOYPAD_START;
			if(g_joy & IN_SELECT) g_gb.direct.joypad |= JOYPAD_SELECT;
			if(g_joy & IN_UP)     g_gb.direct.joypad |= JOYPAD_UP;
			if(g_joy & IN_DOWN)   g_gb.direct.joypad |= JOYPAD_DOWN;
			if(g_joy & IN_LEFT)   g_gb.direct.joypad |= JOYPAD_LEFT;
			if(g_joy & IN_RIGHT)  g_gb.direct.joypad |= JOYPAD_RIGHT;

			g_gb.direct.frame_skip = (skip ? true : false);
			t = (int)now_ms();
			gb_run_frame(&g_gb);
			t = (int)now_ms() - t;
			frames++;

			/* adaptive frame skip */
			if(t > (int)(frame_ms * 1.4)) frame_skip = 1;
			else if(t < (int)(frame_ms * 0.7)) frame_skip = 0;

			render_blit(f);
			display_flush(1);

			acc += frame_ms;
			if(now_ms() - acc > frame_ms * 4) acc = now_ms();
			if(now_ms() - last_save > 20000.0) { save_cart_ram(); last_save = now_ms(); }
		} else {
			usleep(1000);
		}
	}

	save_cart_ram();
	snprintf(logbuf, sizeof(logbuf), "stop %s frames=%lu", g_rompath, frames);
	log_str(logbuf);
	free(g_priv.rom);
	g_priv.rom = NULL;
	return 0;
}

int main(int argc, char **argv)
{
	input_t in;
	int sel = 0, scroll = 0, running = 1;
	char msg[32];

	cfg_load();
	if(argc > 1) {
		int i, sc = cfg_get_int("scale", g_cfg.scale);
		g_cfg.scale = sc;
	}
	mkdir("/mnt/UDISK/system/gb", 0755);
	mkdir("/mnt/UDISK/system/gb/save", 0755);
	mkdir(g_cfg.romdir, 0755);

	log_str("gbapp boot");

	if(fb_open(&g_fb, "/dev/fb0") != 0) {
		log_str("fb open failed");
		return 1;
	}
	{
		int mr = fb_set_mode(&g_fb, 256, 238);
		char l[80];
		snprintf(l, sizeof(l), "setmode=%d fb=%dx%d stride=%d bpp=%d scale=%d",
			 mr, g_fb.w, g_fb.h, g_fb.stride, g_fb.bpp, g_cfg.scale);
		log_str(l);
		if(mr == 0) {
			munmap(g_fb.mem, g_fb.maplen);
			close(g_fb.fd);
			g_fb.fd = -1; g_fb.mem = NULL;
			if(fb_open(&g_fb, "/dev/fb0") != 0) { log_str("fb reopen failed"); return 1; }
		}
	}
	input_open(&in, "/dev/input/event0");
	/* wait until the key used to start us is released */
	{
		int guard = 0;
		while(in.state && guard++ < 200) { usleep(20000); input_poll(&in); }
		input_poll(&in);
	}
	scan_roms();

	snprintf(msg, sizeof(msg), "SCALE %d", g_cfg.scale);

	while(running) {
		int rows;
		draw_menu(&g_fb, sel, scroll, msg);
		msg[0] = 0;
		input_poll(&in);
		input_log(&in, "key");
		if(in.press & IN_DOWN) { if(sel + 1 < g_romcount) sel++; }
		if(in.press & IN_UP)   { if(sel > 0) sel--; }
		if(in.press & (IN_A | IN_START)) {
			if(g_romcount > 0) {
				int r = run_game(&g_fb, &in, sel);
				if(r) {
					snprintf(msg, sizeof(msg), "LOAD FAIL %d", r);
					log_str(msg);
				}
			}
		}
		if(in.press & IN_B) {
			/* leave to caller (launcher falls back to SEGA app) */
			break;
		}
		rows = (g_dh > 0) ? (g_dh - 26) / 14 : 12;
		if(sel < scroll) scroll = sel;
		if(sel >= scroll + rows) scroll = sel - rows + 1;
		usleep(40000);
	}

	input_log(&in, "exit");
	return 0;
}