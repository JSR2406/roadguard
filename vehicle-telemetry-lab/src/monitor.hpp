#pragma once
#include "decoder.h"
#include <array>
#include <charconv>
#include <cstdint>
#include <deque>
#include <limits>
#include <optional>
#include <string>
#include <string_view>

struct Frame { uint64_t time_ms{}; uint32_t id{}; std::array<uint8_t,8> data{}; size_t len{}; };
template<class T> bool number(std::string_view s, T& out, int base=10) {
    if(s.empty()) return false;
    auto r=std::from_chars(s.data(),s.data()+s.size(),out,base);
    return r.ec==std::errc{} && r.ptr==s.data()+s.size();
}
inline std::optional<Frame> parse(std::string_view line) {
    if(line.size()>128) return {};
    const auto a=line.find(','), b=a==line.npos?line.npos:line.find(',',a+1);
    if(a==line.npos||b==line.npos||line.find(',',b+1)!=line.npos) return {};
    Frame f;
    auto id=line.substr(a+1,b-a-1);
    auto payload=line.substr(b+1);
    if(!number(line.substr(0,a),f.time_ms)||id.size()!=3||!number(id,f.id,16)||f.id>0x7ff||payload.size()%2||payload.size()>16) return {};
    f.len=payload.size()/2;
    for(size_t i=0;i<f.len;++i) {
        unsigned n=0;
        if(!number(payload.substr(i*2,2),n,16) || n>255) return {};
        f.data[i]=static_cast<uint8_t>(n);
    }
    return f;
}
struct Stats { uint64_t accepted{}, malformed{}, unknown{}, rejected{}, duplicate{}, gap_events{}, rollback{}, stale_gaps{}, evicted{}; };
class Monitor {
    size_t capacity_;
    std::deque<telemetry> samples_;
    std::optional<uint64_t> last_time_;
    std::optional<uint8_t> last_seq_;
public:
    explicit Monitor(size_t capacity=128):capacity_(capacity?capacity:1){}
    Stats stats;
    std::optional<telemetry> ingest(const Frame& f) {
        telemetry t{};
        const auto result=decode_demo_frame(f.id,f.data.data(),f.len,&t);
        if(result==DEC_UNKNOWN_ID){++stats.unknown;return {};}
        if(result!=DEC_OK){++stats.rejected;return {};}
        if(last_time_&&f.time_ms<*last_time_){++stats.rollback;return {};}
        if(last_seq_&&t.sequence==*last_seq_){++stats.duplicate;return {};}
        if(last_time_&&f.time_ms-*last_time_>1000)++stats.stale_gaps;
        if(last_seq_&&t.sequence!=static_cast<uint8_t>(*last_seq_+1))++stats.gap_events;
        last_time_=f.time_ms;last_seq_=t.sequence;
        if(samples_.size()==capacity_){samples_.pop_front();++stats.evicted;}
        samples_.push_back(t);++stats.accepted;return t;
    }
    std::optional<telemetry> ingest_line(std::string_view line) {
        auto f=parse(line);
        if(!f){++stats.malformed;return {};}
        return ingest(*f);
    }
    [[nodiscard]] size_t retained() const {return samples_.size();}
};
