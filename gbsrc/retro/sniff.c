#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/mman.h>

#define BASE 0x01c23c00UL
#define LEN  0x9c

int main(int argc, char **argv)
{
	const char *out = argc > 1 ? argv[1] : "/tmp/sniff.txt";
	int secs = argc > 2 ? atoi(argv[2]) : 15;
	int fd, i, k;
	volatile unsigned char *m;
	FILE *f;

	fd = open("/dev/mem", O_RDWR | O_SYNC);
	if(fd < 0) { perror("open /dev/mem"); return 1; }
	m = mmap(NULL, 4096, PROT_READ | PROT_WRITE, MAP_SHARED, fd, BASE & ~4095UL);
	if(m == MAP_FAILED) { perror("mmap"); return 1; }
	m += (BASE & 4095UL);
	f = fopen(out, "w");
	if(!f) { perror("fopen"); return 1; }

	for(k = 0; k < secs * 5; k++) {
		fprintf(f, "t=%d.%d ", k / 5, (k % 5) * 2);
		for(i = 0; i < LEN; i += 4) {
			uint32_t v = *(volatile uint32_t *)(m + i);
			fprintf(f, "%02x=%08x ", i, v);
		}
		fprintf(f, "\n");
		fflush(f);
		usleep(200000);
	}
	fclose(f);
	return 0;
}
