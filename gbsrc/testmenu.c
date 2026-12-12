#define main gbapp_main_unused
#include "gbapp.c"
#undef main
int main(void)
{
	static unsigned char mem[1024 * 238];
	fbdev_t f;
	int x, y;
	memset(&f, 0, sizeof(f));
	f.mem = mem; f.w = 256; f.h = 238; f.stride = 1024; f.bpp = 32;
	g_fb = f;
	strcpy(g_cfg.romdir, "/tmp/roms");
	scan_roms();
	printf("found %d roms\n", g_romcount);
	draw_menu(&g_fb, 1, 0, "SCALE 150");
	{
		FILE *o = fopen("menu.ppm", "wb");
		fprintf(o, "P6\n256 238\n255\n");
		for(y = 0; y < 238; y++)
			for(x = 0; x < 256; x++) {
				unsigned int *p = (unsigned int *)(mem + y * 1024 + x * 4);
				unsigned int c = *p;
				fputc((c >> 16) & 0xff, o); fputc((c >> 8) & 0xff, o); fputc(c & 0xff, o);
			}
		fclose(o);
	}
	return 0;
}
