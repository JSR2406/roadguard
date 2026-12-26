#include "monitor.hpp"
#include <iostream>
#include <fstream>
#include <iomanip>
#include <chrono>
#include <cerrno>
#include <cstring>
#include <linux/can.h>
#include <linux/can/raw.h>
#include <net/if.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>
#include <algorithm>

// Simulation only; no CAN send API, no real-vehicle interface argument.
static int virtual_can(Monitor& m) {
    const unsigned index=if_nametoindex("vcan0");
    if(!index){std::cerr<<"vcan0 is not available; use CSV replay\n"; return 2;}
    int fd=socket(PF_CAN,SOCK_RAW|SOCK_CLOEXEC,CAN_RAW);
    if(fd<0){std::cerr<<std::strerror(errno)<<'\n';return 2;}
    struct Guard {int fd; ~Guard(){close(fd);}} guard{fd};
    const can_filter filter{0x321, CAN_SFF_MASK|CAN_EFF_FLAG|CAN_RTR_FLAG|CAN_ERR_FLAG};
    if(setsockopt(fd,SOL_CAN_RAW,CAN_RAW_FILTER,&filter,sizeof(filter))<0){std::cerr<<"filter failed\n";return 2;}
    sockaddr_can addr{};addr.can_family=AF_CAN;addr.can_ifindex=static_cast<int>(index);
    if(bind(fd,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))<0){std::cerr<<"bind failed\n";return 2;}
    const auto started=std::chrono::steady_clock::now();
    while(std::chrono::steady_clock::now()-started<std::chrono::seconds(5)){
        pollfd pfd{fd,POLLIN,0};int r=poll(&pfd,1,200);
        if(r<0&&errno==EINTR)continue;
        if(r<0||(pfd.revents&(POLLERR|POLLHUP|POLLNVAL))){std::cerr<<"poll failed\n";return 2;}
        if(r==0)continue;
        can_frame raw{};auto bytes=read(fd,&raw,sizeof(raw));
        if(bytes!=static_cast<ssize_t>(sizeof(raw))||raw.len>8||(raw.can_id&(CAN_EFF_FLAG|CAN_RTR_FLAG|CAN_ERR_FLAG))){++m.stats.malformed;continue;}
        Frame f{};f.id=raw.can_id&CAN_SFF_MASK;f.len=raw.len;
        f.time_ms=static_cast<uint64_t>(std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-started).count());
        std::copy_n(raw.data,f.len,f.data.begin());m.ingest(f);
    }
    return 0;
}
static void summary(const Monitor&m) {
    const auto&s=m.stats;
    std::cout<<"{\"accepted\":"<<s.accepted<<",\"malformed\":"<<s.malformed<<",\"unknown\":"<<s.unknown
        <<",\"rejected\":"<<s.rejected<<",\"duplicate\":"<<s.duplicate<<",\"gap_events\":"<<s.gap_events
        <<",\"rollback\":"<<s.rollback<<",\"stale_gaps\":"<<s.stale_gaps<<",\"evicted\":"<<s.evicted
        <<",\"retained\":"<<m.retained()<<"}\n";
}
int main(int argc,char**argv) {
    Monitor m;
    if(argc!=2){std::cerr<<"usage: telemetry-lab <synthetic.csv | --vcan>\n";return 2;}
    if(std::string_view(argv[1])=="--vcan"){int status=virtual_can(m);if(!status)summary(m);return status;}
    std::ifstream input(argv[1]);
    if(!input){std::cerr<<"could not open replay\n";return 2;}
    std::string line;
    while(std::getline(input,line)){
        if(!line.empty()&&line.back()=='\r')line.pop_back();
        if(line.empty()||line[0]=='#')continue;
        if(auto t=m.ingest_line(line)){
            std::cout<<"{\"speed_kmh\":"<<std::fixed<<std::setprecision(1)<<t->speed_tenths/10.0
                <<",\"temperature_c\":"<<t->temp_tenths/10.0<<",\"sequence\":"<<static_cast<unsigned>(t->sequence)<<"}\n";
        }
    }
    if(input.bad()){std::cerr<<"read failed\n";return 2;}
    summary(m);return 0;
}
