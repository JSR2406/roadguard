#include "monitor.hpp"
#include <cassert>
#include <iostream>
int main(){
    unsigned checks=0;
    auto check=[&](bool p){++checks;assert(p);};
    auto f=parse("10,321,012C00FAFF");
    check(f&&f->id==0x321&&f->len==5);
    telemetry t{};
    check(decode_demo_frame(f->id,f->data.data(),f->len,&t)==DEC_OK);
    check(t.speed_tenths==300&&t.temp_tenths==250&&t.sequence==255);
    check(!parse("10,XYZ,00"));check(!parse("10,800,00"));check(!parse("10,321,0"));
    check(!parse("10,321,GG"));check(!parse("10,321,000000000000000000"));
    check(!parse("10,321,01,02"));check(!parse("-1,321,00"));
    check(!parse("18446744073709551616,321,00"));
    check(decode_demo_frame(0x322,f->data.data(),5,&t)==DEC_UNKNOWN_ID);
    check(decode_demo_frame(0x321,f->data.data(),4,&t)==DEC_BAD_LENGTH);
    check(decode_demo_frame(0x321,nullptr,5,&t)==DEC_BAD_LENGTH);
    check(decode_demo_frame(0x321,f->data.data(),5,nullptr)==DEC_BAD_LENGTH);
    auto negative=parse("10,321,0000FF9C00");
    check(negative&&decode_demo_frame(negative->id,negative->data.data(),negative->len,&t)==DEC_OK&&t.temp_tenths==-100);
    auto high=parse("10,321,FFFF000000");
    check(high&&decode_demo_frame(high->id,high->data.data(),high->len,&t)==DEC_BAD_VALUE);
    Monitor m(2);
    check(m.ingest_line("10,321,012C00FAFF").has_value());
    check(m.ingest_line("20,321,012C00FA00").has_value());
    check(m.stats.gap_events==0);
    check(!m.ingest_line("21,321,012C00FA00"));
    check(m.stats.duplicate==1);
    check(!m.ingest_line("19,321,012C00FA01"));
    check(m.stats.rollback==1);
    check(m.ingest_line("1500,321,012C00FA02").has_value());
    check(m.stats.gap_events==1&&m.stats.stale_gaps==1);
    check(m.retained()==2&&m.stats.evicted==1);
    check(!m.ingest_line("1600,322,012C00FA03")&&m.stats.unknown==1);
    check(!m.ingest_line("1600,321,00")&&m.stats.rejected==1);
    check(!m.ingest_line("bad")&&m.stats.malformed==1);
    check(m.stats.accepted==3);
    std::cout<<checks<<" assertions passed\n";
}
