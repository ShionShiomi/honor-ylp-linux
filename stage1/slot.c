// SPDX-License-Identifier: GPL-2.0-only
// Stage 1 has no media writer. The legacy s2-readonly mode stays strict.
#include "slot-gpt.h"

int main(int argc,char **argv) {
    setbuf(stderr,NULL);
    must(argc==2 && getppid()==1 && geteuid()==0);
    int defer=!strcmp(argv[1],"s2-prepare");
    must(defer || !strcmp(argv[1],"s2-readonly"));
    must(!mkdir(RUN,0700));
    char id[64];
    health(id);
    int lun=boot_lun();
    fprintf(stderr,"S2 BOOT_LUN=%d\n",lun);
    discover();
    snapshot(&before);
    validate(&before,defer);
    int c=select_slot(&before,lun,defer);
    fprintf(stderr,"S2 LU%d entry=%d current=%c boot_lun=%d attr=%02x peer=%02x\n",
            LU,boot[c].idx+1,'a'+c,lun,attr(&before,boot[c]),attr(&before,boot[1-c]));
    if (defer) {
        struct proof receipt={0};
        proof(&receipt,id,&before);
        record(RUN "/preflight",&receipt,sizeof(receipt));
        fprintf(stderr,"S2 PREFLIGHT %s no writes\n",
                attr(&before,boot[c])&64 ? "successful" : "pending");
    } else {
        fprintf(stderr,"S2 ALREADY no writes\n");
    }
    return 0;
}
