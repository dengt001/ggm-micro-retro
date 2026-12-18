/* menulauncher - framebuffer game menu for the Game Gear Micro (F1C100s).
 *
 * Hangs in front of the stock SEGA app: at boot /app runs this, it lists the
 * ROMs found under /retro/roms and starts the matching libretro host:
 *
 *   fc  -> /retro/nesapp_arm   (QuickNES)
 *   gb  -> /retro/gbapp_arm    (Gambatte)   gbc too
 * MD and SMS are dropped on purpose: only GB/GBC/FC are kept on this build.
 *
 * Keys: up/down move, left/right page, A or START play, START+SELECT quit.
 * Last entry runs the original SEGA app (kept as /app.orig).
 *
 * Test on a desktop:  menulauncher --fakefb --shot menu.ppm
 * List the menu:      menulauncher --list --root <romroot>
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <stdint.h>
#include <unistd.h>
#include <dirent.h>
#include <fcntl.h>
#include <errno.h>
#include <time.h>
#include <stdarg.h>
#include <sys/ioctl.h>
#include <sys/resource.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <sys/reboot.h>
#include <linux/fb.h>
#include <linux/input.h>

#include "font8x8_basic.h"

static char g_diagroot[200] = "/mnt/UDISK/system/retro";

static void diag(const char *fmt, ...)
{
	char path[260], line[256];
	va_list ap;
	FILE *f;
	va_start(ap, fmt);
	vsnprintf(line, sizeof(line), fmt, ap);
	va_end(ap);
	snprintf(path, sizeof(path), "%s/log/diag.txt", g_diagroot);
	f = fopen(path, "a");
	if(!f) return;
	fprintf(f, "%s\n", line);
	fflush(f);
	fsync(fileno(f));
	fclose(f);
}

/* ---------- panel bring-up (what the stock SEGA app does) ---------- */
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

static void sysfs_write(const char *path, const char *val)
{
	int fd = open(path, O_WRONLY);
	if(fd < 0) return;
	if(write(fd, val, strlen(val)) < 0) { /* ignore */ }
	close(fd);
}

static void backlight_on(void)
{
	char p[128];
	if(access("/sys/class/pwm/pwmchip0/pwm0", F_OK) != 0) {
		sysfs_write("/sys/class/pwm/pwmchip0/export", "0");
		usleep(120000);
	}
	snprintf(p, sizeof(p), "/sys/class/pwm/pwmchip0/pwm0/period");
	sysfs_write(p, "80000");
	snprintf(p, sizeof(p), "/sys/class/pwm/pwmchip0/pwm0/duty_cycle");
	sysfs_write(p, "80000");
	snprintf(p, sizeof(p), "/sys/class/pwm/pwmchip0/pwm0/enable");
	sysfs_write(p, "1");
	sysfs_write("/sys/kernel/screen_update/lcdporch", "24");
	diag("backlight on (80000/80000, porch 24)");
}

static int disp_cmd(int fd, unsigned cmd, unsigned layer, struct dispcfg *c)
{
	struct dispreq r;
	int rc;
	r.screen = 0; r.layer = layer; r.cfg = (unsigned)(size_t)c; r.extra = 0;
	errno = 0;
	rc = ioctl(fd, cmd, &r);
	diag("disp %#04x layer=%u rc=%d errno=%d", cmd, layer, rc, errno);
	return rc;
}

static void disp_init(void)
{
	struct dispcfg cfg;
	int fd, i;

	/* our layer payload is a guess (it claims 256x238 / 240x180). Behind the
	   stock app it was harmless, on a cold boot it may well switch the layer
	   off. A flag file lets us skip it without rebuilding. */
	if(access("/mnt/UDISK/system/retro/nodisp", F_OK) == 0) {
		diag("disp skipped (nodisp flag present)");
		return;
	}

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

	fd = open("/dev/disp", O_RDWR);
	if(fd < 0) { diag("open /dev/disp failed errno=%d", errno); return; }
	disp_cmd(fd, 0x43, 3, &cfg);
	disp_cmd(fd, 0x42, 3, &cfg);
	disp_cmd(fd, 0x40, 3, &cfg);
	for(i = 0; i < 3; i++) disp_cmd(fd, 0x41, (unsigned)i, &cfg);
	close(fd);
}

#define FB_W 240      /* visible glass width */
#define FB_H 240      /* driver frame height (only 180 rows visible) */
#define UI_W 240
#define UI_H_VIS 180
#define ROW_H 11
#define HEAD_H 16
#define FOOT_H 12
#define LIST_Y HEAD_H
#define FOOT_Y (UI_H_VIS - FOOT_H)
#define ROWS ((FOOT_Y - LIST_Y) / ROW_H)
#define BAND_Y UI_H_VIS          /* everything below is off-glass on the real panel */
#define MAXENT 128
#define ROMROOT_MAX 200

/* ---------- entries ---------- */
struct ent {
	char rom[180];      /* absolute rom path */
	char name[44];      /* display name */
	int core;           /* 0 fc, 1 gb/gbc, -1 stock app, -2 reboot */
	char tag[4];
	uint32_t color;
};

static struct ent g_ent[MAXENT];
static int g_nent;
static int g_sel, g_top;

/* ---------- settings page ----------
 * Visual config stored back into retro.cfg so the cores read it; nothing here
 * is hardcoded in a binary. Each setting is one row: a key, a label, and a
 * fixed list of values. Left/right (or A) cycles the value, START/B goes back. */
struct setting {
	const char *key;       /* retro.cfg key */
	const char *label;
	const char **vals;     /* NULL-terminated option list */
	int n;
};
static const char *view_vals[3]  = { "fit", "1:1", NULL };
static const char *border_vals[3] = { "on", "off", NULL };
static const char *pal_vals[5]   = { "disabled", "GBC", "auto", "internal", NULL };
static struct setting g_settings[] = {
	{ "view",    "SCREEN", view_vals,   2 },
	{ "border",  "BORDER",  border_vals, 2 },
	{ "palette", "PALETTE", pal_vals,    4 },
};
#define NSETTING (sizeof(g_settings) / sizeof(g_settings[0]))
static int g_set_sel;      /* selected setting row */
static int g_in_settings;  /* 1 = settings page open, 0 = game list */
static int g_lastkey;          /* last evdev code seen, shown on screen for 2 s */
static double g_lastkey_t;
/* on the handheld nande is mounted at /mnt/UDISK/system; in the FEL
   recovery system the same tree shows up somewhere else, so keep it configurable */
static char g_root[ROMROOT_MAX] = "/mnt/UDISK/system/retro";
static const char *CORE_NAME[4] = { "nesapp_arm", "gbapp_arm", "ngpapp_arm", "pceapp_arm" };

/* ---------- framebuffer ---------- */
static unsigned char *g_fb;
static int g_fbw = FB_W, g_fbh = FB_H, g_fbstride = FB_W * 4, g_fbbpp = 32, g_fbfd = -1;
static int g_fake;
static uint32_t *g_fakebuf;

static int g_fbpages = 1;
static unsigned char *g_local;   /* our own frame, copied to every candidate slot */
static unsigned char *g_smem;    /* full panel memory */
static size_t g_smemlen;
static size_t g_framesz;

static int fb_open(void)
{
	struct fb_var_screeninfo vi;
	struct fb_fix_screeninfo fi;
	void *m;
	size_t maplen;

	if(g_fake) {
		if(!g_fakebuf) g_fakebuf = (uint32_t *)calloc((size_t)FB_H * 256, 4);
		if(!g_fakebuf) return -5;
		g_fb = (unsigned char *)g_fakebuf;
		g_fbw = 256; g_fbh = FB_H; g_fbbpp = 32; g_fbstride = 256 * 4;
		return 0;
	}
	g_fbfd = open("/dev/fb0", O_RDWR);
	if(g_fbfd < 0) return -1;
	memset(&vi, 0, sizeof(vi));
	if(ioctl(g_fbfd, FBIOGET_VSCREENINFO, &vi) < 0) return -2;

	/* Do NOT change the mode. The kernel logo is on screen in the mode the
	   driver booted with, so that mode is known good; forcing 256x238 here
	   left the panel dark on a cold boot (the stock app had already set it
	   when we tested behind it). Use whatever the driver gives us. */
	diag("var0 %dx%d virt %dx%d bpp=%d pixclock=%d l=%d r=%d u=%d d=%d hsync=%d vsync=%d sync=%d vmode=%d yoff=%d act=%d",
	     (int)vi.xres, (int)vi.yres, (int)vi.xres_virtual, (int)vi.yres_virtual,
	     (int)vi.bits_per_pixel, (int)vi.pixclock,
	     (int)vi.left_margin, (int)vi.right_margin, (int)vi.upper_margin, (int)vi.lower_margin,
	     (int)vi.hsync_len, (int)vi.vsync_len, (int)vi.sync, (int)vi.vmode,
	     (int)vi.yoffset, (int)vi.activate);

	if(ioctl(g_fbfd, FBIOGET_FSCREENINFO, &fi) < 0) return -3;
	diag("fix smem_start=%08x smem_len=%d line=%d type=%d visual=%d",
	     (unsigned)fi.smem_start, (int)fi.smem_len, (int)fi.line_length,
	     (int)fi.type, (int)fi.visual);
	g_fbw = (int)vi.xres;
	g_fbh = (int)vi.yres;
	g_fbbpp = (int)vi.bits_per_pixel;
	g_fbstride = (int)(fi.line_length ? fi.line_length : (unsigned)(g_fbw * (g_fbbpp / 8)));
	diag("var %dx%d stride=%d bpp=%d yoff=%d smem=%d",
	     g_fbw, g_fbh, g_fbstride, g_fbbpp, (int)vi.yoffset, (int)fi.smem_len);

	/* map the whole panel memory, not just one frame: the driver starts life
	   with yres_virtual=480 (double buffered) and we cannot tell from userland
	   which slot the LCD is scanning, so we fill them all */
	g_smemlen = fi.smem_len ? fi.smem_len : (size_t)960 * 480;
	m = mmap(NULL, g_smemlen, PROT_READ | PROT_WRITE, MAP_SHARED, g_fbfd, 0);
	if(m == MAP_FAILED) return -4;
	g_smem = (unsigned char *)m;
	memset(g_smem, 0, g_smemlen);

	g_framesz = (size_t)g_fbstride * g_fbh;
	g_local = (unsigned char *)calloc(1, g_framesz);
	if(!g_local) return -5;
	g_fb = g_local;
	g_fbpages = 1;

	if(ioctl(g_fbfd, FBIOBLANK, 0) < 0) {
		if(ioctl(g_fbfd, FBIOBLANK, 1) < 0) diag("blank failed errno=%d", errno);
	}
	return 0;
}

static void fb_close(void)
{
	if(g_fbfd >= 0) {
		if(g_smem) munmap(g_smem, g_smemlen);
		close(g_fbfd);
		g_fbfd = -1;
	}
	g_smem = NULL;
	g_fb = NULL;
}

static void fb_flush(void)
{
	int fd;
	size_t i, page;

	if(g_fake) return;
	if(g_smem && g_local && g_framesz) {
		/* fill every page of the panel memory: we cannot tell from userland
		   which slot the LCD is scanning out of */
		for(i = 0, page = 0; page + g_framesz <= g_smemlen; i++, page += g_framesz) {
			memcpy(g_smem + page, g_local, g_framesz);
			if(i > 8) break;
		}
		if(g_fbfd >= 0) fsync(g_fbfd);
	}
	(void)fd;
	{
		/* the module eats whatever we write; try several payload shapes in turn */
		static const char *pay[] = { "1\n", "0\n", "1", "2\n", "240\n" };
		static int k = 0;
		const char *v = pay[k++ % 5];
		fd = open("/sys/kernel/screen_update/update", O_WRONLY);
		if(fd >= 0) {
			if(write(fd, v, strlen(v)) < 0) { /* ignore */ }
			close(fd);
		}
	}
}

static void px(int x, int y, uint32_t c)
{
	unsigned char *p;
	if(!g_fb || x < 0 || y < 0 || x >= g_fbw || y >= g_fbh) return;
	p = g_fb + (size_t)y * g_fbstride;
	if(g_fbbpp == 32) {
		((uint32_t *)p)[x] = c;
	} else if(g_fbbpp == 16) {
		((uint16_t *)p)[x] = (uint16_t)((((c >> 19) & 0x1f) << 11) | (((c >> 10) & 0x3f) << 5) | ((c >> 3) & 0x1f));
	}
}

static void fill(int x, int y, int w, int h, uint32_t c)
{
	int i, j;
	for(j = 0; j < h; j++)
		for(i = 0; i < w; i++)
			px(x + i, y + j, c);
}

static void clear(uint32_t c)
{
	fill(0, 0, g_fbw, g_fbh, c);
}

static void text(int x, int y, const char *s, uint32_t c, int scale)
{
	int i, b, sx, sy;
	for(; *s; s++, x += 8 * scale) {
		unsigned ch = (unsigned char)*s;
		if(ch >= 128) ch = '?';
		for(b = 0; b < 8; b++) {
			unsigned char row = (unsigned char)font8x8_basic[ch][b];
			for(i = 0; i < 8; i++) {
				if(!(row & (1u << i))) continue;
				for(sy = 0; sy < scale; sy++)
					for(sx = 0; sx < scale; sx++)
						px(x + i * scale + sx, y + b * scale + sy, c);
			}
		}
	}
}

static int text_w(const char *s, int scale) { return (int)strlen(s) * 8 * scale; }

static double now_ms(void)
{
	struct timespec ts;
	clock_gettime(CLOCK_MONOTONIC, &ts);
	return (double)ts.tv_sec * 1000.0 + (double)ts.tv_nsec / 1000000.0;
}

/* one line per new key code, so the real mapping can be checked later */
static void log_key_once(int code)
{
	static unsigned char seen[512];
	char path[300];
	FILE *f;

	if(code < 0 || code >= (int)sizeof(seen) || seen[code]) return;
	seen[code] = 1;
	snprintf(path, sizeof(path), "%s/log/keys.txt", g_root);
	f = fopen(path, "a");
	if(!f) return;
	fprintf(f, "code=%d\n", code);
	fclose(f);
}


/* Verbose key trail: the d-pad on this unit reports through one gpio-keys line
 * and the menu "jumps" two rows for a single tap. Guessing at the cause wasted
 * several boots, so record every event with its timestamp and the action it
 * produced; log/keys2.txt then shows exactly how many actions one tap made. */
static double g_klog_t0;
static int g_klog_n;

static void klog(const char *fmt, ...)
{
	char path[300], line[160];
	va_list ap;
	FILE *f;

	if(g_klog_n > 4000) return;          /* never let the log fill nande */
	va_start(ap, fmt);
	vsnprintf(line, sizeof(line), fmt, ap);
	va_end(ap);
	snprintf(path, sizeof(path), "%s/log/keys2.txt", g_root);
	f = fopen(path, "a");
	if(!f) return;
	if(!g_klog_n) fprintf(f, "=== keys2\n");
	fprintf(f, "%6.0f %s\n", g_klog_t0 > 0 ? now_ms() - g_klog_t0 : 0.0, line);
	fclose(f);
	g_klog_n++;
}

static int first_boot_pending(void)
{
	char path[300];
	FILE *f;

	snprintf(path, sizeof(path), "%s/log/firstboot.ok", g_root);
	f = fopen(path, "r");
	if(f) { fclose(f); return 0; }
	return 1;
}

static void mark_first_boot_done(void)
{
	char path[300];
	FILE *f;

	snprintf(path, sizeof(path), "%s/log/firstboot.ok", g_root);
	f = fopen(path, "w");
	if(f) { fprintf(f, "1\n"); fclose(f); }
}

static void run_stock_app(void)
{
	fb_close();
	if(fork() == 0) {
		int rc = chdir("/mnt/UDISK/system");
		(void)rc;
		execl("/mnt/UDISK/system/app.orig", "app.orig", (char *)NULL);
		_exit(127);
	}
	_exit(0);
}

/* ---------- names ---------- */
static void slug_name(const char *file, char *out, size_t outsz)
{
	char tmp[128];
	const char *base;
	size_t n;
	int i;

	base = strrchr(file, '/');
	base = base ? base + 1 : file;
	snprintf(tmp, sizeof(tmp), "%s", base);
	n = strlen(tmp);
	if(n > 3 && !strcasecmp(tmp + n - 3, ".gz")) tmp[n - 3] = 0;
	n = strlen(tmp);
	{
		char *dot = strrchr(tmp, '.');
		if(dot) *dot = 0;
	}
	/* drop the system prefix we added when packing */
	if(!strncasecmp(tmp, "fc_", 3) || !strncasecmp(tmp, "gb_", 3))
		memmove(tmp, tmp + 3, strlen(tmp + 3) + 1);
	else if(!strncasecmp(tmp, "gbc_", 4))
		memmove(tmp, tmp + 4, strlen(tmp + 4) + 1);
	for(i = 0; tmp[i]; i++) {
		if(tmp[i] == '_') tmp[i] = ' ';
		else if(tmp[i] >= 'a' && tmp[i] <= 'z') tmp[i] = (char)(tmp[i] - 32);
	}
	snprintf(out, outsz, "%s", tmp);
}

static int load_names(char names[][2][200], int max)
{
	char path[300];
	char line[420];
	FILE *f;
	int n = 0;

	snprintf(path, sizeof(path), "%s/names.txt", g_root);
	f = fopen(path, "r");
	if(!f) return 0;
	while(n < max && fgets(line, sizeof(line), f)) {
		char *eq, *p;
		line[strcspn(line, "\r\n")] = 0;
		eq = strchr(line, '=');
		if(!eq) continue;
		*eq = 0;
		p = eq + 1;
		while(*p == ' ' || *p == '\t') p++;
		snprintf(names[n][0], 200, "%s", line);
		snprintf(names[n][1], 200, "%s", p);
		n++;
	}
	fclose(f);
	return n;
}

/* ---------- scan ---------- */
struct group {
	const char *dir;
	const char *tag;
	int core;
	uint32_t color;
};

static const struct group GROUPS[] = {
	{ "fc",  "FC",  0, 0xE05858 },
	{ "gb",  "GB",  1, 0x66B266 },
	{ "gbc", "GBC", 1, 0xB070D0 },
	{ "ngp", "NGP", 2, 0x4FA8E0 },
	{ "pce", "PCE", 3, 0xE89040 },
	/* MD/SMS dropped on purpose; NGP uses RACE, PCE uses Beetle PCE Fast. */
};

static int is_rom(const char *name, int core)
{
	size_t n = strlen(name);
	if(n < 3) return 0;
	if(n > 3 && !strcasecmp(name + n - 3, ".gz")) n -= 3;
	if(core == 0) return n > 4 && !strncasecmp(name + n - 4, ".nes", 4);
	if(core == 1) return (n > 3 && !strncasecmp(name + n - 3, ".gb", 3)) ||
	                    (n > 4 && !strncasecmp(name + n - 4, ".gbc", 4));
	if(core == 2) return (n > 4 && !strncasecmp(name + n - 4, ".ngp", 4)) ||
	                    (n > 4 && !strncasecmp(name + n - 4, ".ngc", 4)) ||
	                    (n > 4 && !strncasecmp(name + n - 4, ".npc", 4));
	if(core == 3) return n > 4 && !strncasecmp(name + n - 4, ".pce", 4);
	return 0;
}

static int cmp_ent(const void *a, const void *b)
{
	return strcmp(((const struct ent *)a)->name, ((const struct ent *)b)->name);
}

static void add_entry(const char *rom, const char *file, int core, const char *tag,
                      uint32_t color, char names[][2][200], int nn)
{
	char rel[200];
	int i;

	if(g_nent >= MAXENT - 2) return;
	rel[0] = 0;
	{
		const char *r = rom;
		if(!strncmp(r, g_root, strlen(g_root))) {
			r += strlen(g_root);
			if(*r == '/') r++;
		}
		snprintf(rel, sizeof(rel), "%s", r);
	}
	memset(&g_ent[g_nent], 0, sizeof(g_ent[0]));
	snprintf(g_ent[g_nent].rom, sizeof(g_ent[g_nent].rom), "%s", rom);
	g_ent[g_nent].core = core;
	snprintf(g_ent[g_nent].tag, 4, "%s", tag);
	g_ent[g_nent].color = color;
	slug_name(file, g_ent[g_nent].name, sizeof(g_ent[g_nent].name));
	for(i = 0; i < nn; i++) {
		if(!strcmp(names[i][0], rel)) {
			snprintf(g_ent[g_nent].name, sizeof(g_ent[g_nent].name), "%s", names[i][1]);
			break;
		}
	}
	g_nent++;
}

static void scan(void)
{
	static char names[128][2][200];
	int nn = load_names(names, 128);
	unsigned gi;

	g_nent = 0;
	for(gi = 0; gi < sizeof(GROUPS) / sizeof(GROUPS[0]); gi++) {
		char dir[300];
		DIR *d;
		struct dirent *de;
		int first = g_nent;

		snprintf(dir, sizeof(dir), "%s/roms/%s", g_root, GROUPS[gi].dir);
		d = opendir(dir);
		if(!d) continue;
		while((de = readdir(d)) != NULL) {
			char full[360];
			if(de->d_name[0] == '.') continue;
			if(!is_rom(de->d_name, GROUPS[gi].core)) continue;
			snprintf(full, sizeof(full), "%s/%s", dir, de->d_name);
			add_entry(full, de->d_name, GROUPS[gi].core, GROUPS[gi].tag,
			          GROUPS[gi].color, names, nn);
		}
		closedir(d);
		if(g_nent - first > 1)
			qsort(&g_ent[first], (size_t)(g_nent - first), sizeof(g_ent[0]), cmp_ent);
	}

	/* visual config page: screen mode / border, written back to retro.cfg */
	if(g_nent < MAXENT - 2) {
		memset(&g_ent[g_nent], 0, sizeof(g_ent[0]));
		g_ent[g_nent].core = -3;
		snprintf(g_ent[g_nent].tag, 4, "SET");
		g_ent[g_nent].color = 0xE0B040;
		snprintf(g_ent[g_nent].name, sizeof(g_ent[g_nent].name), "SETTINGS");
		g_nent++;
	}

	/* the stock SEGA player stays reachable, then a reboot entry */
	if(g_nent < MAXENT - 1) {
		memset(&g_ent[g_nent], 0, sizeof(g_ent[0]));
		g_ent[g_nent].core = -1;
		snprintf(g_ent[g_nent].tag, 4, "SEG");
		g_ent[g_nent].color = 0x8899AA;
		snprintf(g_ent[g_nent].name, sizeof(g_ent[g_nent].name), "STOCK SEGA APP");
		g_nent++;
	}
	memset(&g_ent[g_nent], 0, sizeof(g_ent[0]));
	g_ent[g_nent].core = -2;
	snprintf(g_ent[g_nent].tag, 4, "SYS");
	g_ent[g_nent].color = 0x8899AA;
	snprintf(g_ent[g_nent].name, sizeof(g_ent[g_nent].name), "RESTART SYSTEM");
	g_nent++;
}

/* ---------- draw ---------- */
static void draw(void)
{
	int i, y;
	char buf[64];

	clear(0x000000);
	fill(0, 0, UI_W, HEAD_H, 0x121B2E);
	fill(0, HEAD_H - 1, UI_W, 1, 0x36456B);
	text(4, 4, "RETRO STATION", 0xFFFFFF, 1);
	snprintf(buf, sizeof(buf), "%d/%d", g_nent ? g_sel + 1 : 0, g_nent);
	text(UI_W - 4 - text_w(buf, 1), 4, buf, 0x9FB4D8, 1);

	if(g_sel < g_top) g_top = g_sel;
	if(g_sel >= g_top + ROWS) g_top = g_sel - ROWS + 1;
	if(g_top < 0) g_top = 0;

	for(i = 0; i < ROWS && g_top + i < g_nent; i++) {
		int idx = g_top + i;
		int sel = (idx == g_sel);
		y = LIST_Y + i * ROW_H;
		if(sel) {
			fill(0, y, UI_W, ROW_H, 0x2A4E8C);
			fill(0, y, 3, ROW_H, g_ent[idx].color);
		}
		fill(6, y + 1, 28, ROW_H - 2, sel ? 0x3A62A8 : 0x1A2233);
		text(7, y + 2, g_ent[idx].tag, g_ent[idx].color, 1);
		text(38, y + 2, g_ent[idx].name, sel ? 0xFFFFFF : 0xBFC8D8, 1);
	}

	fill(0, FOOT_Y, UI_W, 1, 0x36456B);
	if(g_nent > ROWS) {
		int bar = (FOOT_Y - LIST_Y) * ROWS / (g_nent ? g_nent : 1);
		int pos = LIST_Y + (FOOT_Y - LIST_Y - bar) * g_top / (g_nent - ROWS > 0 ? g_nent - ROWS : 1);
		if(bar < 8) bar = 8;
		fill(UI_W - 3, LIST_Y, 2, FOOT_Y - LIST_Y, 0x1A2233);
		fill(UI_W - 3, pos, 2, bar, 0x6F86B8);
	}
	text(4, FOOT_Y + 2, "1/2/START PLAY  START+2 EXIT", 0x8A97AD, 1);
	{
		/* position readout: on a 41-entry list this is the only way to tell
		 * one step from three when the d-pad misbehaves */
		char pb[16];
		snprintf(pb, sizeof(pb), "%d/%d", g_sel + 1, g_nent);
		text(UI_W - 4 - text_w(pb, 1), 3, pb, 0xE0B040, 1);
	}
	if(g_lastkey && now_ms() - g_lastkey_t < 2000.0) {
		char kb[16];
		snprintf(kb, sizeof(kb), "K:%d", g_lastkey);
		text(UI_W - 4 - text_w(kb, 1), FOOT_Y + 2, kb, 0xE0B040, 1);
	}

	/* geometry probe: this band only shows if the glass is taller than 180 */
	fill(0, BAND_Y, UI_W, g_fbh > BAND_Y ? g_fbh - BAND_Y : 0, 0x7A1A1A);
	text(4, BAND_Y + 4, "BAND 180-240", 0xFFE0A0, 1);
	text(4, BAND_Y + 16, "IF YOU SEE THIS", 0xFFE0A0, 1);
	text(4, BAND_Y + 28, "GLASS IS 240 TALL", 0xFFE0A0, 1);
	{
		char gb[48];
		snprintf(gb, sizeof(gb), "FB %dx%d", g_fbw, g_fbh);
		text(4, BAND_Y + 44, gb, 0xFFFFFF, 1);
	}
	fb_flush();
}

/* ---------- input ---------- */
static int g_evfd = -1;
static int g_dpadmin;                  /* 1 = up/down report the opposite key */
static int g_dpdlr;                    /* 1 = left/right report the opposite key */
static unsigned char g_kst[512];       /* debounced key state (bitmap snapshot) */
static unsigned char g_kcnt[512];      /* consecutive low samples while held */
static unsigned char g_kprev[512];     /* state at the previous tick, for edges */
static int g_kinv = -1;                /* 1 = idle reads as pressed (active-low) */

/* the only keys this handheld has; anything else in the bitmap is noise */
static int known_code(int c)
{
	return c == KEY_UP || c == KEY_DOWN || c == KEY_LEFT || c == KEY_RIGHT ||
	       c == BTN_TL || c == BTN_TR || c == BTN_START;
}

static int key_snapshot(unsigned char *raw)
{
	unsigned long bits[0x300 / (8 * sizeof(unsigned long)) + 2];
	int i, w = (int)(8 * sizeof(unsigned long));

	if(g_evfd < 0) return -1;
	memset(bits, 0, sizeof(bits));
	if(ioctl(g_evfd, EVIOCGKEY(sizeof(bits)), bits) < 0) return -1;
	{
		/* junk guard: an idle key bitmap carries a handful of bits, not
		 * hundreds. If the ioctl lies, use the event stream instead. */
		int n = 0, k;
		for(k = 0; k < (int)(sizeof(bits) / sizeof(bits[0])); k++)
			n += __builtin_popcountl(bits[k]);
		if(n > 32) return -1;
	}
	for(i = 0; i < 512; i++)
		raw[i] = (unsigned char)((bits[i / w] >> (i % w)) & 1UL);
	return 0;
}

/* Refresh g_kst from the kernel key bitmap. The event stream on this panel
 * loses releases, which used to leave keys latched so the list scrolled by
 * itself; the bitmap cannot lie. Two clean low samples are required before a
 * key counts as released, so contact bounce cannot cut a hold short. */
static void keys_poll(void)
{
	static unsigned char raw[512];
	struct input_event ev;
	int i;

	if(g_evfd < 0) return;
	if(key_snapshot(raw) == 0) {
		if(g_kinv < 0) {
			int n = 0, junk = 0, j;
			for(j = 0; j < 512; j++) {
				if(!raw[j]) continue;
				if(known_code(j)) n++; else junk++;
			}
			g_kinv = (n >= 4 && junk <= 3);
			klog("polarity=%s idle_ones=%d junk=%d", g_kinv ? "INVERTED" : "normal", n, junk);
		}
		for(i = 0; i < 512; i++) {
			int v = g_kinv ? !raw[i] : (raw[i] != 0);
			if(v) { g_kst[i] = 1; g_kcnt[i] = 0; }
			else if(g_kst[i] && ++g_kcnt[i] >= 2) { g_kst[i] = 0; g_kcnt[i] = 0; }
		}
		while(read(g_evfd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) { }
	} else {
		while(read(g_evfd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
			if(ev.type != EV_KEY || ev.code < 0 || ev.code >= 512) continue;
			g_kst[ev.code] = (unsigned char)((ev.value ? 1 : 0) ^ (g_kinv > 0));
		}
		return;
	}
	/* dual-source merge, same rule as the cores: events also speak even when
	 * the bitmap works, so a face button whose bitmap bit is frozen still
	 * lands. The event's own value is authoritative for that key. */
	while(read(g_evfd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
		if(ev.type != EV_KEY || ev.code < 0 || ev.code >= 512) continue;
		if(!known_code(ev.code)) continue;
		g_kst[ev.code] = (unsigned char)(ev.value ? 1 : 0);
		g_kcnt[ev.code] = 0;
	}
}

static int read_key(int *code, int *value)
{
	struct input_event ev;
	while(g_evfd >= 0 && read(g_evfd, &ev, sizeof(ev)) == (ssize_t)sizeof(ev)) {
		if(ev.type != EV_KEY) continue;
		*code = ev.code;
		*value = ev.value;
		g_lastkey = ev.code;
		g_lastkey_t = now_ms();
		log_key_once(ev.code);
		return 1;
	}
	return 0;
}

static int is_up(int c)   { return c == BTN_DPAD_UP || c == KEY_UP; }
static int is_down(int c) { return c == BTN_DPAD_DOWN || c == KEY_DOWN; }
static int is_left(int c) { return c == BTN_DPAD_LEFT || c == KEY_LEFT; }
static int is_right(int c){ return c == BTN_DPAD_RIGHT || c == KEY_RIGHT; }
/* real hardware: button 1 = BTN_TL, button 2 = BTN_TR, START = BTN_START,
 * and there is no SELECT key at all */
static int is_a(int c)    { return c == BTN_TL || c == BTN_SOUTH || c == KEY_Z
                                 || c == KEY_ENTER || c == KEY_SPACE; }
static int is_b(int c)    { return c == BTN_TR || c == BTN_EAST || c == KEY_X || c == KEY_LEFTCTRL; }
static int is_start(int c){ return c == BTN_START; }

/* System navigation follows the physical keys. It never picks up the game-side
 * button remap (btn1/btn2), but it does honour the one d-pad wiring flag in
 * retro.cfg ("dpad=invert"), because that flag describes the hardware, not a
 * game: if the panel reports KEY_DOWN for the up key, the menu has to flip it
 * too or the list runs backwards while the games are correct. */
static int nav_up(int c)   { return g_dpadmin ? is_down(c) : is_up(c); }
static int nav_down(int c) { return g_dpadmin ? is_up(c) : is_down(c); }
static int nav_left(int c) { return g_dpdlr ? is_right(c) : is_left(c); }
static int nav_right(int c){ return g_dpdlr ? is_left(c) : is_right(c); }

/* ---------- retro.cfg (shared with the cores) ---------- */
static int cfg_read_str(const char *key, char *out, size_t n)
{
	char path[300], line[256];
	FILE *f;
	size_t kl = strlen(key);

	if(out && n) out[0] = 0;
	snprintf(path, sizeof(path), "%s/retro.cfg", g_root);
	f = fopen(path, "r");
	if(!f) return 0;
	while(fgets(line, sizeof(line), f)) {
		char *p = line;
		while(*p == ' ' || *p == '\t') p++;
		if(strncmp(p, key, kl) || p[kl] != '=') continue;
		p += kl + 1;
		while(*p == ' ' || *p == '\t') p++;
		{
			size_t i = strlen(p);
			while(i && (p[i-1] == '\n' || p[i-1] == '\r' || p[i-1] == ' ')) p[--i] = 0;
		}
		if(out && n) snprintf(out, n, "%s", p);
		fclose(f);
		return 1;
	}
	fclose(f);
	return 0;
}

/* replace (or append) a single key, leaving every other line untouched */
static void cfg_write_str(const char *key, const char *val)
{
	char path[300], tmp[300], line[256];
	FILE *in, *out;
	size_t kl = strlen(key);
	int done = 0;

	snprintf(path, sizeof(path), "%s/retro.cfg", g_root);
	snprintf(tmp, sizeof(tmp), "%s/retro.cfg.new", g_root);
	in = fopen(path, "r");
	out = fopen(tmp, "w");
	if(!out) { if(in) fclose(in); return; }
	if(in) {
		while(fgets(line, sizeof(line), in)) {
			char *p = line;
			while(*p == ' ' || *p == '\t') p++;
			if(!done && !strncmp(p, key, kl) && p[kl] == '=') {
				fprintf(out, "%s=%s\n", key, val);
				done = 1;
				continue;
			}
			fputs(line, out);
		}
		fclose(in);
	}
	if(!done) fprintf(out, "%s=%s\n", key, val);
	if(fflush(out) != 0) { }
	fclose(out);
	rename(tmp, path);
}

/* index of the setting's current value in its option list; default 0 */
static int setting_index(struct setting *s)
{
	char cur[16];
	int i;
	cfg_read_str(s->key, cur, sizeof(cur));
	for(i = 0; i < s->n; i++)
		if(!strcasecmp(cur, s->vals[i])) return i;
	return 0;
}

static void setting_cycle(struct setting *s, int dir)
{
	int i = setting_index(s);
	i = (i + dir + s->n) % s->n;
	cfg_write_str(s->key, s->vals[i]);
	klog("setting %s=%s", s->key, s->vals[i]);
}

/* short display label for a palette config value; stored value stays the
 * core-internal token, only the on-screen text is remapped. */
static const char *pal_label(const char *v)
{
	if(!strcasecmp(v, "disabled")) return "GRAY";
	if(!strcasecmp(v, "GBC"))      return "GREEN";
	if(!strcasecmp(v, "auto"))     return "AUTO";
	if(!strcasecmp(v, "internal")) return "CUSTOM";
	return v;
}

static void draw_settings(void)
{
	int i, y;

	clear(0x000000);
	fill(0, 0, UI_W, HEAD_H, 0x121B2E);
	fill(0, HEAD_H - 1, UI_W, 1, 0x36456B);
	text(4, 4, "SETTINGS", 0xFFFFFF, 1);
	text(UI_W - 4 - text_w("A/B BACK", 1), 4, "A/B BACK", 0x9FB4D8, 1);

	for(i = 0; i < NSETTING; i++) {
		struct setting *s = &g_settings[i];
		char cur[16], line[40];
		int sel = (i == g_set_sel);
		y = LIST_Y + i * ROW_H;
		if(sel) {
			fill(0, y, UI_W, ROW_H, 0x2A4E8C);
			fill(0, y, 3, ROW_H, 0xE0B040);
		}
		text(6, y + 2, s->label, sel ? 0xFFFFFF : 0xBFC8D8, 1);
		cfg_read_str(s->key, cur, sizeof(cur));
		if(!cur[0]) snprintf(cur, sizeof(cur), "%s", s->vals[0]);
		if(!strcmp(s->key, "palette")) snprintf(cur, sizeof(cur), "%s", pal_label(cur));
		snprintf(line, sizeof(line), "< %s >", cur);
		text(UI_W - 6 - text_w(line, 1), y + 2, line, sel ? 0xE0B040 : 0x9FB4D8, 1);
	}

	fill(0, FOOT_Y, UI_W, 1, 0x36456B);
	text(4, FOOT_Y + 2, "UP/DN SELECT  L/R CHANGE", 0x8A97AD, 1);
	fb_flush();
}

/* handle one press edge on the settings page; returns 1 to go back to list */
static int settings_key(int code)
{
	if(nav_up(code)) {
		if(g_set_sel > 0) g_set_sel--;
		draw_settings();
		return 0;
	}
	if(nav_down(code)) {
		if(g_set_sel < NSETTING - 1) g_set_sel++;
		draw_settings();
		return 0;
	}
	if(nav_left(code))  { setting_cycle(&g_settings[g_set_sel], -1); draw_settings(); return 0; }
	if(nav_right(code)) { setting_cycle(&g_settings[g_set_sel],  1); draw_settings(); return 0; }
	if(is_a(code) || is_start(code) || is_b(code)) { g_in_settings = 0; draw(); return 1; }
	return 0;
}

/* ---------- launch ---------- */
/* ---------- one-shot d-pad calibration ----------
 * The panel's d-pad has been reported both ways during this project and every
 * guess cost a flash cycle, so the menu can measure it once: run with
 * log/dpadcal present, press the four directions as asked, and the result is
 * written back into retro.cfg (the same flag the cores read). */
static int dpad_cal_wanted(void)
{
	char p[300];
	FILE *f;

	snprintf(p, sizeof(p), "%s/log/dpadcal", g_root);
	f = fopen(p, "r");
	if(!f) return 0;
	fclose(f);
	return 1;
}

static void dpad_cal_done(void)
{
	char p[300], q[300];

	snprintf(p, sizeof(p), "%s/log/dpadcal", g_root);
	snprintf(q, sizeof(q), "%s/log/dpadcal.done", g_root);
	rename(p, q);
}

static void cal_msg(const char *a, const char *b)
{
	draw();
	fill(20, 68, UI_W - 40, 44, 0x101820);
	fill(20, 68, UI_W - 40, 1, 0xE0B040);
	fill(20, 111, UI_W - 40, 1, 0xE0B040);
	text(28, 76, a, 0xFFFFFF, 1);
	if(b) text(28, 92, b, 0x66DD66, 1);
	fb_flush();
}

/* wait for the next physical d-pad press; -1 on timeout */
static int cal_wait(int ms)
{
	double t0 = now_ms();
	int i, j;

	for(;;) {
		keys_poll();
		for(i = 0; i < 512; i++) {
			if(g_kst[i] && !g_kprev[i]) {
				g_kprev[i] = 1;
				if(is_up(i) || is_down(i) || is_left(i) || is_right(i)) {
					double r0 = now_ms();
					/* wait for the finger to come off, so the next step starts clean */
					while(now_ms() - r0 < 2000.0) {
						keys_poll();
						if(!g_kst[i]) break;
						usleep(20000);
					}
					for(j = 0; j < 512; j++) g_kprev[j] = g_kst[j];
					return i;
				}
			} else if(!g_kst[i] && g_kprev[i]) {
				g_kprev[i] = 0;
			}
		}
		if(now_ms() - t0 > (double)ms) return -1;
		usleep(20000);
	}
}

static void dpad_calibrate(void)
{
	static const char *lbl[4] = { "PRESS  UP", "PRESS  DOWN", "PRESS  LEFT", "PRESS  RIGHT" };
	int codes[4];
	int i, udinv, lrinv;

	for(i = 0; i < 4; i++) codes[i] = -1;
	klog("dpadcal start");
	for(i = 0; i < 4; i++) {
		char sub[24];
		snprintf(sub, sizeof(sub), "STEP %d / 4", i + 1);
		cal_msg("D-PAD CHECK", lbl[i]);
		text(28, 104, sub, 0x9FB4D8, 1);
		fb_flush();
		codes[i] = cal_wait(9000);
		klog("dpadcal step%d code=%d", i, codes[i]);
		if(codes[i] < 0) break;
	}

	/* decide each axis on its own: a unit can have up/down crossed while
	 * left/right is fine, and one shared flag then breaks the other axis */
	if(codes[0] > 0 && is_up(codes[0])) udinv = 0;
	else if(codes[0] > 0 && is_down(codes[0])) udinv = 1;
	else udinv = g_dpadmin;

	if(codes[2] > 0 && is_left(codes[2])) lrinv = 0;
	else if(codes[2] > 0 && is_right(codes[2])) lrinv = 1;
	else lrinv = g_dpdlr;

	if(codes[0] > 0 || codes[2] > 0) {
		cfg_write_str("dpad", udinv ? "invert" : "normal");
		cfg_write_str("dpadlr", lrinv ? "invert" : "normal");
		g_dpadmin = udinv;
		g_dpdlr = lrinv;
		klog("dpadcal ok ud=%d lr=%d codes=%d,%d,%d,%d", udinv, lrinv,
		     codes[0], codes[1], codes[2], codes[3]);
		cal_msg(udinv || lrinv ? "D-PAD: ADJUSTED" : "D-PAD: NORMAL", "SAVED, STARTING MENU");
	} else {
		klog("dpadcal timeout, keeping dpadmin=%d", g_dpadmin);
		cal_msg("D-PAD CHECK SKIPPED", "KEEPING CURRENT SETTING");
	}
	usleep(700000);
	dpad_cal_done();
}

static int run_entry(int idx)
{
	struct ent *e = &g_ent[idx];
	pid_t pid;
	int st;

	clear(0x000000);
	text(28, 100, "LOADING", 0xFFFFFF, 2);
	text(28, 124, e->name, 0x9FB4D8, 1);
	fb_flush();
	fb_close();

	pid = fork();
	if(pid == 0) {
		char lp[400];
		int lf;
		if(chdir("/mnt/UDISK/system") < 0) {
			/* cores use absolute paths, so a missing cwd is harmless */
		}
		snprintf(lp, sizeof(lp), "%s/log/core.log", g_root);
		lf = open(lp, O_WRONLY | O_CREAT | O_TRUNC, 0644);
		if(lf >= 0) { dup2(lf, 1); dup2(lf, 2); close(lf); }
		/* gameapp.sh caps stack at 1MB; cores need more. Raise it. */
		{
			struct rlimit rl;
			rl.rlim_cur = 8 * 1024 * 1024;
			rl.rlim_max = 8 * 1024 * 1024;
			setrlimit(RLIMIT_STACK, &rl);
		}
		if(e->core < 0) {
			fprintf(stderr, "child: exec stock %s\n", "/mnt/UDISK/system/app.orig");
			fflush(stderr);
			execl("/mnt/UDISK/system/app.orig", "app.orig", (char *)NULL);
			fprintf(stderr, "child: stock exec failed errno=%d\n", errno);
			fflush(stderr);
		} else {
			char core[360];
			struct stat sb;
			int ok = stat(e->rom, &sb);
			snprintf(core, sizeof(core), "%s/%s", g_root, CORE_NAME[e->core]);
			fprintf(stderr, "child: core=%s rom=%s romstat=%d size=%ld\n",
			        core, e->rom, ok, ok == 0 ? (long)sb.st_size : -1L);
			fflush(stderr);
			execl(core, core, e->rom, "--sysdir", g_root, (char *)NULL);
			fprintf(stderr, "child: exec failed core=%s errno=%d (%s)\n",
			        core, errno, strerror(errno));
			fflush(stderr);
		}
		_exit(127);
	}
	if(pid > 0) {
		waitpid(pid, &st, 0);
		if(WIFSIGNALED(st)) diag("core '%s' killed by signal %d", e->name, WTERMSIG(st));
		else diag("core '%s' exit code %d", e->name, WEXITSTATUS(st));
	}
	usleep(120000);
	if(fb_open() != 0) return -1;
	if(g_fake) return 0;
	draw();
	return 0;
}

int main(int argc, char **argv)
{
	const char *shot = NULL, *fbshot = NULL;
	int list = 0, i, want_sel = 0, want_settings = 0, set_idx = -1, set_dir = 0;

	for(i = 1; i < argc; i++) {
		if(!strcmp(argv[i], "--fakefb")) g_fake = 1;
		else if(!strcmp(argv[i], "--shot") && i + 1 < argc) { shot = argv[++i]; g_fake = 1; }
		else if(!strcmp(argv[i], "--settings")) want_settings = 1;
		else if(!strcmp(argv[i], "--list")) list = 1;
		else if(!strcmp(argv[i], "--fbshot") && i + 1 < argc) { fbshot = argv[++i]; }
		else if(!strcmp(argv[i], "--root") && i + 1 < argc) { snprintf(g_root, sizeof(g_root), "%s", argv[++i]); }
		else if(!strcmp(argv[i], "--index") && i + 1 < argc) want_sel = atoi(argv[++i]);
		else if(!strcmp(argv[i], "--set") && i + 2 < argc) { set_idx = atoi(argv[++i]); set_dir = atoi(argv[++i]); }
	}

	snprintf(g_diagroot, sizeof(g_diagroot), "%s", g_root);
	scan();
	if(want_sel > 0 && want_sel < g_nent) g_sel = want_sel;

	if(set_idx >= 0 && set_idx < NSETTING) {
		setting_cycle(&g_settings[set_idx], set_dir);
		printf("set %s=%s\n", g_settings[set_idx].key, g_settings[set_idx].vals[setting_index(&g_settings[set_idx])]);
		return 0;
	}

	if(list) {
		for(i = 0; i < g_nent; i++)
			printf("%2d  %-4s core=%2d  %-30s %s\n", i, g_ent[i].tag, g_ent[i].core,
			       g_ent[i].name, g_ent[i].rom);
		return 0;
	}

	diag("boot root=%s entries=%d", g_root, g_nent);
	backlight_on();
	disp_init();
	if(fb_open() != 0) {
		diag("fb_open FAILED");
		fprintf(stderr, "no framebuffer\n");
		run_stock_app();
		return 8;
	}
	diag("fb %dx%d stride=%d bpp=%d pages=%d", g_fbw, g_fbh, g_fbstride, g_fbbpp, g_fbpages);
	draw();
	diag("first draw done, firstboot=%d", first_boot_pending());

	if(want_settings) { g_in_settings = 1; g_set_sel = 0; draw_settings(); }

	if(shot || fbshot) {
		FILE *o = fopen(shot ? shot : fbshot, "wb");
		int x, y;
		if(!o) return 7;
		fprintf(o, "P6\n%d %d\n255\n", g_fbw, g_fbh);
		for(y = 0; y < g_fbh; y++) {
			const uint32_t *r = (const uint32_t *)(g_fb + (size_t)y * g_fbstride);
			for(x = 0; x < g_fbw; x++) {
				uint32_t c = r[x];
				fputc((int)((c >> 16) & 0xff), o);
				fputc((int)((c >> 8) & 0xff), o);
				fputc((int)(c & 0xff), o);
			}
		}
		fclose(o);
		return 0;
	}

	g_evfd = open("/dev/input/event0", O_RDONLY | O_NONBLOCK);
	g_klog_t0 = now_ms();
	klog("menu open evfd=%d entries=%d", g_evfd, g_nent);

	/* Safety net for the very first boot with this launcher: if the buttons
	 * do not reach us, fall back to the original SEGA app instead of leaving
	 * a dead menu on screen. */
	if(first_boot_pending()) {
		double t0 = now_ms();
		int pressed = 0, left;
		for(;;) {
			int code, value;
			double el = now_ms() - t0;
			if(el > 15000.0) break;
			while(read_key(&code, &value)) {
				(void)code;
				if(value) { pressed = 1; break; }
			}
			if(pressed) break;
			left = (int)((15000.0 - el) / 1000.0) + 1;
			draw();
			fill(20, 88, g_fbw - 40, 62, 0x101820);
			fill(20, 88, g_fbw - 40, 1, 0xE0B040);
			fill(20, 149, g_fbw - 40, 1, 0xE0B040);
			text(30, 96, "FIRST BOOT CHECK", 0xFFFFFF, 1);
			text(30, 110, "PRESS ANY BUTTON NOW", 0x66DD66, 1);
			text(30, 122, "TO KEEP THIS MENU", 0x66DD66, 1);
			{
				char cb[32];
				snprintf(cb, sizeof(cb), "STOCK APP IN %2ds", left);
				text(30, 134, cb, 0xE0B040, 1);
			}
			fb_flush();
			usleep(100000);
		}
		mark_first_boot_done();
		if(!pressed) run_stock_app();
		draw();
	}

	{
		char dv[32];
		cfg_read_str("dpad", dv, sizeof(dv));
		g_dpadmin = !strcasecmp(dv, "invert");
		cfg_read_str("dpadlr", dv, sizeof(dv));
		g_dpdlr = !strcasecmp(dv, "invert");
		if(dpad_cal_wanted()) dpad_calibrate();
	}

{
		/* Physical-key navigation driven by the kernel key bitmap. The old
		 * event-edge machine latched keys whenever a release went missing, so
		 * the list scrolled by itself and two taps could arrive per press. */
		static double khold[512], krep[512], kacc[512];
		static int combo, mrep;
		char v[32];
		int i;

		/* Holding the d-pad used to auto-repeat after 450 ms, which on a
		 * 41-entry list made a single game almost impossible to land on: you
		 * overshoot, correct, overshoot again. One press now means exactly one
		 * step. menurepeat=1 in retro.cfg brings back a deliberately slow
		 * repeat (900 ms, then every 300 ms) for people who want it. */
		mrep = cfg_read_str("menurepeat", v, sizeof(v)) && v[0] == '1';

		cfg_read_str("dpad", v, sizeof(v));
		g_dpadmin = !strcasecmp(v, "invert");
		cfg_read_str("dpadlr", v, sizeof(v));
		g_dpdlr = !strcasecmp(v, "invert");
		klog("dpad ud=%d lr=%d", g_dpadmin, g_dpdlr);

		for(i = 0; i < 512; i++) { g_kst[i] = 0; g_kcnt[i] = 0; g_kprev[i] = 0; }
		keys_poll();

		for(;;) {
			int redraw = 0;
			double now;

			keys_poll();
			now = now_ms();

			for(i = 0; i < 512; i++) {
				if(!known_code(i)) continue;
				if(g_kst[i] && !g_kprev[i]) {          /* press edge */
					g_kprev[i] = 1;
					/* contact bounce on the polled gpio line can look like
					 * press-release-press; refuse a second press of the same
					 * key for 260 ms so one tap is always one step */
					if(now - kacc[i] < 260.0) { klog("bnc  %d", i); continue; }
					kacc[i] = now;
					g_lastkey = i;
					g_lastkey_t = now;
					log_key_once(i);
					klog("dn   %d", i);
					khold[i] = now;
					krep[i] = now;
					if(g_in_settings) {
						settings_key(i);
						continue;
					}
					if(nav_up(i)) {
						if(g_sel > 0) { g_sel--; redraw = 1; }
					} else if(nav_down(i)) {
						if(g_sel < g_nent - 1) { g_sel++; redraw = 1; }
					} else if(nav_left(i)) {
						g_sel -= ROWS; if(g_sel < 0) g_sel = 0; redraw = 1;
					} else if(nav_right(i)) {
						g_sel += ROWS; if(g_sel > g_nent - 1) g_sel = g_nent - 1; redraw = 1;
					} else if(is_start(i) || is_a(i) || is_b(i)) {
						if(g_ent[g_sel].core == -3) {
							g_in_settings = 1;
							g_set_sel = 0;
							draw_settings();
						} else if(g_ent[g_sel].core <= -2) { sync(); reboot(RB_AUTOBOOT); }
						else {
							run_entry(g_sel);
							/* the game swallowed whatever was still down: resync */
							keys_poll();
							for(int j = 0; j < 512; j++) g_kprev[j] = g_kst[j];
							for(int j = 0; j < 512; j++) khold[j] = now_ms();
							redraw = 1;
						}
					}
				} else if(!g_kst[i] && g_kprev[i]) {   /* release edge */
					g_kprev[i] = 0;
					klog("up   %d", i);
				}
			}

			/* optional slow repeat for a held direction */
			if(!g_in_settings) for(i = 0; i < 512; i++) {
				if(!known_code(i)) continue;
				if(!mrep) break;
				if(!g_kst[i] || now - khold[i] < 900.0 || now - krep[i] < 300.0) continue;
				krep[i] = now;
				if(nav_up(i)) {
					if(g_sel > 0) { g_sel--; redraw = 1; }
				} else if(nav_down(i)) {
					if(g_sel < g_nent - 1) { g_sel++; redraw = 1; }
				}
			}

			/* START + button 2 + up, held ~2 s: leave the menu for the stock app */
			if(!g_in_settings && g_kst[BTN_START] && g_kst[BTN_TR] &&
			   (g_dpadmin ? g_kst[KEY_DOWN] : g_kst[KEY_UP])) {
				if(++combo > 100) { sync(); return 0; }
			} else combo = 0;

			if(redraw) {
				draw();
				klog("sel  %d", g_sel);
			}
			usleep(20000);
		}
	}
	return 0;
}