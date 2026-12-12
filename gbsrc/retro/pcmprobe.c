/* pcmprobe - minimal ALSA hw_params probe for the Game Gear Micro codec. */
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <sys/ioctl.h>

typedef struct { uint32_t bits[8]; } abi_mask;
typedef struct { uint32_t min, max, flags; } abi_int;
typedef struct {
	uint32_t flags;
	abi_mask masks[3], mres[5];
	abi_int intervals[12], ires[9];
	uint32_t rmask, cmask, info, msbits, rate_num, rate_den;
	uint32_t fifo_size;
	uint8_t reserved[64];
} abi_hwparams;
typedef struct { int32_t result; void *buf; uint32_t frames; } abi_xferi;

#define IO_HW_PARAMS _IOWR('A', 0x11, abi_hwparams)
#define IO_PREPARE   _IO('A', 0x40)
#define IO_WRITEI    _IOW('A', 0x50, abi_xferi)

static void s(abi_int *v, uint32_t lo, uint32_t hi){ v->min=lo; v->max=hi; v->flags=4; }

static int g_rmask_mode;

static void base(abi_hwparams *p)
{
	memset(p, 0, sizeof(*p));
	p->rmask = g_rmask_mode ? 0xffffffffu : 0;
	p->masks[0].bits[0] |= 1u << 3;
	p->masks[1].bits[0] |= 1u << 2;
	p->masks[2].bits[0] |= 1u;
}

static void try_one(const char *what, abi_hwparams *p)
{
	int fd;
	if(!g_rmask_mode && p->rmask == 0)
		p->rmask = (1u<<0)|(1u<<1)|(1u<<2)|(1u<<10)|(1u<<11)|(1u<<13)|(1u<<15);
	fd = open("/dev/snd/pcmC0D0p", O_RDWR);
	int rc;
	if(fd < 0) { printf("%-26s open failed errno=%d\n", what, errno); return; }
	rc = ioctl(fd, IO_HW_PARAMS, p);
	printf("%-26s rc=%d errno=%d rate=%u per=%u buf=%u\n", what, rc,
	       rc < 0 ? errno : 0,
	       p->intervals[11-8].min, p->intervals[13-8].min, p->intervals[17-8].min);
	if(rc == 0) {
		abi_xferi x; static int16_t buf[2048*2];
		int prd = ioctl(fd, IO_PREPARE);
		int wr;
		memset(buf, 0, sizeof(buf));
		x.result = 0; x.buf = buf; x.frames = 1024;
		wr = ioctl(fd, IO_WRITEI, &x);
		printf("   prepare=%d(errno=%d) writei=%d(errno=%d) frames=%d\n",
		       prd, prd < 0 ? errno : 0, wr, wr < 0 ? errno : 0, (int)x.result);
	}
	close(fd);
}

int main(void)
{
	abi_hwparams p;
	printf("sizeof hw=%u xferi=%u cmd=%u\n", (unsigned)sizeof(abi_hwparams),
	       (unsigned)sizeof(abi_xferi), (unsigned)IO_HW_PARAMS);
	for(g_rmask_mode = 0; g_rmask_mode < 2; g_rmask_mode++)
		printf("--- rmask mode %s ---\n", g_rmask_mode ? "~0" : "explicit");
	base(&p); try_one("masks only", &p);
	base(&p); s(&p.intervals[10-8],2,2); try_one("+ch2", &p);
	base(&p); s(&p.intervals[10-8],2,2); s(&p.intervals[11-8],44100,44100); try_one("+ch2 44100", &p);
	base(&p); s(&p.intervals[10-8],1,1); s(&p.intervals[11-8],44100,44100); try_one("+ch1 44100", &p);
	base(&p); s(&p.intervals[10-8],2,2); s(&p.intervals[11-8],48000,48000); try_one("+ch2 48000", &p);
	base(&p); s(&p.intervals[10-8],2,2); s(&p.intervals[11-8],8000,48000); try_one("+ch2 8000-48000", &p);
	base(&p); s(&p.intervals[10-8],2,2); s(&p.intervals[11-8],44100,44100);
	s(&p.intervals[13-8],1024,1024); s(&p.intervals[15-8],4,4); try_one("+ch2 44100 period", &p);
	base(&p); s(&p.intervals[10-8],2,2); s(&p.intervals[11-8],44100,44100);
	s(&p.intervals[17-8],8192,8192); try_one("+ch2 44100 bufsize", &p);
	return 0;
}
