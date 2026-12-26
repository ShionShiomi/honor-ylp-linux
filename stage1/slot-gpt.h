// SPDX-License-Identifier: GPL-2.0-only
// One board, whole physical LUs discovered by controller and HCTL. Shared by the two S2 stages.
#define _GNU_SOURCE
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <dirent.h>
#include <unistd.h>
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/sysmacros.h>
#include <sys/ioctl.h>
#include <linux/fs.h>
#include "sha.h"

#define BL 4096u
#define LU 4
#define CTRL "/sys/bus/platform/devices/1d84000.ufs"
#define RUN "/run/ylp-slot"
#define COUNT(a) (sizeof(a)/sizeof((a)[0]))
#define must(x) do { if (!(x)) { fprintf(stderr,"S2 STOP line=%d %s\n",__LINE__,#x); exit(1); } } while (0)
typedef unsigned char byte;
struct geometry { unsigned blocks, back, pages; const char *layout; };
struct pos { int lun, idx; };
#include "policy.h"
struct side { byte head[BL], array[4*BL]; };
struct snapshot { struct side copy[6][2]; };
static _Alignas(BL) struct snapshot before;
static uint32_t u32(const byte *p) { uint32_t n; memcpy(&n,p,4); return n; }
static uint64_t u64(const byte *p) { uint64_t n; memcpy(&n,p,8); return n; }
static void store32(byte *p,uint32_t n) { memcpy(p,&n,4); }
static uint32_t crc(const byte *p, size_t n) {
    uint32_t v=~0U;
    while (n--) {
        v ^= *p++;
        for (int i=0;i<8;i++) v=(v>>1) ^ (0xedb88320u & -(v&1));
    }
    return ~v;
}
static void finish(sha256_context *ctx,char hex[65]) {
    byte hash[32];
    sha256_finish(ctx,hash);
    for(int i=0;i<32;i++) sprintf(hex+2*i,"%02x",hash[i]);
}
static void digest(const void *p,size_t n,char hex[65]) {
    sha256_context ctx;
    sha256_starts(&ctx);
    sha256_update(&ctx,p,n);
    finish(&ctx,hex);
}
static uint32_t hcrc(const byte *h) {
    byte tmp[92];
    memcpy(tmp,h,92);
    store32(tmp+16,0);
    return crc(tmp,92);
}
// Input exception only. S1 and 181cd have valid headers, a valid primary,
// and one stale retry value in the CRC-invalid LU4 secondary array.
// Check the observed single firmware debit; never derive a new live counter.
static void check_lag(const struct side *p, unsigned bytes) {
    unsigned k=128*permitted.idx+54;
    must(permitted.lun==LU && k<bytes);
    const byte *primary=p[0].array,*backup=p[1].array;
    must(!memcmp(primary,backup,k) && !memcmp(primary+k+1,backup+k+1,bytes-k-1));
    unsigned now=primary[k],old=backup[k];
    must(!(now&0xc0) && !((now^old)&~0x38u));
    unsigned left=(now>>3)&7,prev=(old>>3)&7;
    must((prev==7 && left==6) ||
         ((prev==6 || prev==4 || prev==2) && left+2==prev));
    fprintf(stderr,"S2 LAG LU4 entry=%d primary=%02x backup=%02x\n",
            permitted.idx+1,now,old);
}
static void validate(const struct snapshot *s, int allow_lag) {
    for (int i=0;i<6;i++) {
        const struct geometry *g=&geom[i];
        unsigned bytes=g->pages*BL;
        int lag=0;
        for(int j=0;j<2;j++) {
            const struct side *side=&s->copy[i][j];
            const byte *h=side->head;
            must(!memcmp(h,"EFI PART",8) && u32(h+8)==0x10000 && u32(h+12)==92 && !u32(h+20));
            must(hcrc(h)==u32(h+16) && u64(h+24)==(j?g->blocks-1:1) &&
                 u64(h+32)==(j?1:g->blocks-1) && u64(h+40)==6 && u64(h+48)==g->back-1);
            must(u64(h+72)==(j?g->back:2) && u32(h+80)==bytes/128 && u32(h+84)==128);
            if(crc(side->array,bytes)!=u32(h+88)){
                if(!allow_lag || i!=LU || j!=1) {
                    fprintf(stderr,"S2 BAD_ARRAY_CRC LU%d copy=%d\n",i,j); exit(1);
                }
                lag=1;
            }
        }
        const struct side *p=s->copy[i];
        must(!memcmp(p[0].head+56,p[1].head+56,16));
        if(lag) check_lag(p,bytes);
        else must(!memcmp(p[0].array,p[1].array,bytes));
        sha256_context ctx;
        char id[65];
        sha256_starts(&ctx);
        sha256_update(&ctx,p[0].head+56,16);
        for(unsigned k=0;k<bytes;k+=128){
            sha256_update(&ctx,p[0].array+k+16,32);
            sha256_update(&ctx,p[0].array+k+56,72);
        }
        finish(&ctx,id);
        must(!strcmp(id,g->layout));
    }
}
static const byte *entry(const struct snapshot *s,struct pos x) {
    return s->copy[x.lun][0].array+128*x.idx;
}
static unsigned attr(const struct snapshot *s,struct pos x) { return entry(s,x)[54]; }
static int select_slot(const struct snapshot *s,int lun,int defer) {
    // The stock active scan takes strictly greater priority, starting at zero.
    int current=-1;
    unsigned best=0;
    for(int i=0;i<2;i++){
        unsigned flags=attr(s,boot[i]);
        if ((flags&4) && (flags&3)>best) { best=flags&3; current=i; }
    }
    // GPT priority and the UFS boot LUN must agree. Neither boot image
    // identifies the running kernel, which is checked separately in health().
    must(current>=0 && current+1==lun);
    // Deployment scope only. The volume name never supplies current.
    must(boot[current].lun==permitted.lun && boot[current].idx==permitted.idx);
    must(!(attr(s,boot[current])&128));
    must(memcmp(entry(s,boot[current]),entry(s,abl[current]),16));
    for(unsigned i=0;i<COUNT(others);i++) {
        struct pos p=others[i][current];
        if (!(attr(s,p)&64)) {
            fprintf(stderr,"S2 OUT_OF_SCOPE LU%d entry=%d\n",p.lun,p.idx+1); exit(1);
        }
    }
    must(current==0 && (defer || (attr(s,boot[current])&64)));
    return current;
}
static void textfile(const char *file,char *buf,size_t cap) {
    int f=open(file,O_RDONLY|O_CLOEXEC);
    must(f>=0);
    ssize_t n=read(f,buf,cap);
    must(n>0 && (size_t)n<cap);
    buf[n]=0;
    if(buf[n-1]=='\n') buf[n-1]=0;
    must(!close(f));
}
static int boot_lun(void) {
    char v[64];
    textfile(CTRL "/attributes/boot_lun_enabled",v,sizeof(v));
    must(!strcmp(v,"0x00000001") || !strcmp(v,"0x00000002"));
    return v[9]-'0';
}
static void health(char id[64]) {
    char v[1024],hash[65];
    textfile("/proc/sys/kernel/random/boot_id",id,64);
    must(strlen(id)==36);
    textfile(CTRL "/ylp_link",v,sizeof(v));
    const char *fault=strstr(v,"fault=");
    must(fault && (fault==v || fault[-1]==' ') && !strncmp(fault,"fault=0",7) &&
         (!fault[7] || fault[7]==' ' || fault[7]=='\n'));
    byte flag[4];
    int fd=open("/sys/firmware/devicetree/base/chosen/honor,ufs-handoff",O_RDONLY);
    must(fd>=0 && read(fd,flag,4)==4 && !memcmp(flag,"\0\0\0\1",4));
    must(!close(fd));
    const char *input[]={"/proc/cmdline","/sys/kernel/notes"};
    const char *wanted[]={CMD,NOTES};
    for(int i=0;i<2;i++){
        fd=open(input[i],O_RDONLY);
        must(fd>=0);
        ssize_t n=read(fd,v,sizeof(v));
        must(n>0 && (size_t)n<sizeof(v) && !close(fd));
        digest(v,n,hash);
        must(!strcmp(hash,wanted[i]));
    }
}
static int disk[6];
static char node[6][64];
static dev_t number[6];
static int open_disk(int i,int flags) {
    int fd=open(node[i],flags|O_NOFOLLOW|O_CLOEXEC);
    struct stat st;
    uint64_t size;
    int sector;
    must(fd>=0 && !fstat(fd,&st) && S_ISBLK(st.st_mode) && st.st_rdev==number[i]);
    must(!ioctl(fd,BLKSSZGET,&sector) && sector==BL);
    must(!ioctl(fd,BLKGETSIZE64,&size) && size==(uint64_t)geom[i].blocks*BL);
    return fd;
}
static void discover(void) {
    char *parent=realpath(CTRL,NULL);
    must(parent && !strncmp(parent,"/sys/devices/",13));
    DIR *dir=opendir("/sys/class/block");
    must(dir);
    struct dirent *ent;
    int seen=0,first=-1;
    while((ent=readdir(dir))){
        const char *n=ent->d_name;
        if(strlen(n)!=3 || strncmp(n,"sd",2) || n[2]<'a' || n[2]>'z') continue;
        char path[256],expected[512],v[64],extra;
        snprintf(path,sizeof(path),"/sys/class/block/%.3s",n);
        char *whole=realpath(path,NULL);
        must(whole);
        if(strncmp(whole,parent,strlen(parent))) {free(whole); continue;}
        int h,l;
        must(sscanf(whole+strlen(parent),"/host%d/target%*d:0:0/%*d:0:0:%d/",&h,&l)==2);
        must(l>=0 && l<6 && !(seen&(1<<l)));
        snprintf(expected,sizeof(expected),"%s/host%d/target%d:0:0/%d:0:0:%d/block/%.3s",parent,h,h,h,l,n);
        must(!strcmp(expected,whole) && (first<0 || first==h));
        first=h;
        free(whole);
        strcat(path,"/dev");
        textfile(path,v,sizeof(v));
        unsigned maj,min;
        must(sscanf(v,"%u:%u%c",&maj,&min,&extra)==2);
        number[l]=makedev(maj,min);
        snprintf(node[l],sizeof(node[l]),"/dev/%.3s",n);
        disk[l]=open_disk(l,O_RDONLY);
        seen|=1<<l;
    }
    must(seen==63);
    closedir(dir);
    free(parent);
}
static void snapshot(struct snapshot *s) {
    for(int i=0;i<6;i++) for(int j=0;j<2;j++){
        struct side *p=&s->copy[i][j];
        size_t bytes=geom[i].pages*BL;
        off_t head=j?geom[i].blocks-1:1;
        off_t start=j?geom[i].back:2;
        must(pread(disk[i],p->head,BL,head*BL)==BL);
        must(pread(disk[i],p->array,bytes,start*BL)==(ssize_t)bytes);
    }
}

// Only the root-owned tmpfs crosses switch_root. Bind the post-root read to
// the same boot, LU4 instance and all twelve GPT copies checked by stage 1.
struct proof {
    char boot_id[64], gpt[65];
    uint64_t diskseq;
};
static void proof(struct proof *p, const char *id, const struct snapshot *image) {
    strcpy(p->boot_id,id);
    digest(image,sizeof(*image),p->gpt);
    must(!ioctl(disk[LU],BLKGETDISKSEQ,&p->diskseq));
}
static void record(const char *path,const void *data,size_t size) {
    int fd=open(path,O_WRONLY|O_CREAT|O_EXCL|O_CLOEXEC,0600);
    must(fd>=0 && write(fd,data,size)==(ssize_t)size && !close(fd));
}
