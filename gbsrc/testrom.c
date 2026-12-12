/* headless smoke test: run a .gb file for N frames, dump last frame as PGM */
#define ENABLE_SOUND 0
#define ENABLE_LCD 1
#include "peanut_gb.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static unsigned char *rom;
static size_t rom_size;
static unsigned char cart[32 * 1024];
static unsigned char shade[144][160];
static int lines_drawn = 0;

static uint8_t cb_rom(struct gb_s *gb, const uint_fast32_t a) { (void)gb; return a < rom_size ? rom[a] : 0xFF; }
static uint8_t cb_ram_r(struct gb_s *gb, const uint_fast32_t a) { (void)gb; return a < sizeof(cart) ? cart[a] : 0xFF; }
static void cb_ram_w(struct gb_s *gb, const uint_fast32_t a, const uint8_t v) { (void)gb; if(a < sizeof(cart)) cart[a] = v; }
static void cb_err(struct gb_s *gb, const enum gb_error_e e, const uint16_t v)
{ (void)gb; fprintf(stderr, "GB error %d at %04X\n", (int)e, v); }
static void cb_line(struct gb_s *gb, const uint8_t *px, const uint_fast8_t l)
{
	int x; (void)gb;
	lines_drawn++;
	if(l >= 144) return;
	for(x = 0; x < 160; x++) shade[l][x] = (unsigned char)(px[x] & 3);
}

int main(int argc, char **argv)
{
	struct gb_s gb;
	int frames = 200, i, f, nonblank = 0;
	char title[20];
	FILE *fp;

	if(argc < 2) { fprintf(stderr, "usage: %s rom.gb [frames]\n", argv[0]); return 2; }
	if(argc > 2) frames = atoi(argv[2]);
	fp = fopen(argv[1], "rb");
	if(!fp) { perror("rom"); return 2; }
	fseek(fp, 0, SEEK_END); rom_size = (size_t)ftell(fp); fseek(fp, 0, SEEK_SET);
	rom = malloc(rom_size); fread(rom, 1, rom_size, fp); fclose(fp);
	memset(cart, 0xFF, sizeof(cart));
	memset(shade, 0, sizeof(shade));

	if(gb_init(&gb, cb_rom, cb_ram_r, cb_ram_w, cb_err, NULL) != GB_INIT_NO_ERROR) {
		fprintf(stderr, "init failed\n"); return 3;
	}
	gb_init_lcd(&gb, cb_line);
	gb_get_rom_name(&gb, title);
	printf("rom=%s size=%u title=[%s] mbc=%d banks=%u rambanks=%u\n",
	       argv[1], (unsigned)rom_size, title, (int)gb.mbc,
	       (unsigned)(gb.num_rom_banks_mask + 1), (unsigned)gb.num_ram_banks);

	/* simple frame timing estimate for the device: count emulated frames in CPU time */
	for(f = 0; f < frames; f++) {
		gb.direct.joypad = (f % 4 == 0) ? 0 : 0;
		gb_run_frame(&gb);
	}
	for(i = 0; i < 144 * 160; i++)
		if(((unsigned char *)shade)[i] != 0) { nonblank = 1; break; }

	{
		FILE *o = fopen("frame.pgm", "wb");
		fprintf(o, "P5\n160 144\n255\n");
		for(i = 0; i < 144; i++) {
			int x;
			for(x = 0; x < 160; x++) fputc(shade[i][x] * 85, o);
		}
		fclose(o);
	}
	printf("frames=%d lines_drawn=%d nonblank=%d\n", frames, lines_drawn, nonblank);
	return nonblank ? 0 : 4;
}