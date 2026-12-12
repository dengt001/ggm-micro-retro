#define main gbapp_main_unused
#include "gbapp.c"
#undef main
int main(void)
{
	static unsigned char mem[1024 * 238];
	fbdev_t f;
	int x, y, i;
	FILE *rf;
	memset(&f, 0, sizeof(f));
	f.mem = mem; f.w = 256; f.h = 238; f.stride = 1024; f.bpp = 32;
	g_fb = f;
	g_cfg.scale = 150;
	rf = fopen("/tmp/dmg-acid2.gb", "rb");
	g_priv.rom_size = 32768;
	g_priv.rom = malloc(32768);
	fread(g_priv.rom, 1, 32768, rf);
	fclose(rf);
	g_priv.cart_ram = malloc(32768);
	memset(g_priv.cart_ram, 0xFF, 32768);
	gb_init(&g_gb, cb_rom_read, cb_cart_ram_read, cb_cart_ram_write, cb_error, &g_priv);
	gb_init_lcd(&g_gb, cb_lcd_draw_line);
	for(i = 0; i < 300; i++) gb_run_frame(&g_gb);
	render_setup(&f);
	render_blit(&f);
	printf("dw=%d dh=%d x0=%d y0=%d\n", g_dw, g_dh, g_x0, g_y0);
	{
		FILE *o = fopen("render.ppm", "wb");
		fprintf(o, "P6\n256 238\n255\n");
		for(y = 0; y < 238; y++)
			for(x = 0; x < 256; x++) {
				unsigned int c = *(unsigned int *)(mem + y * 1024 + x * 4);
				fputc((c >> 16) & 0xff, o); fputc((c >> 8) & 0xff, o); fputc(c & 0xff, o);
			}
		fclose(o);
	}
	return 0;
}
