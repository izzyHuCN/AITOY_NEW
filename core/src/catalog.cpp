#include "hybrid/catalog.hpp"
#include <algorithm>
#include <string>
#include <utility>

namespace hybrid {
namespace {
std::uint32_t u32(const std::uint8_t* p) {
    return std::uint32_t(p[0]) | (std::uint32_t(p[1])<<8) |
           (std::uint32_t(p[2])<<16) | (std::uint32_t(p[3])<<24);
}
std::uint16_t u16(const std::uint8_t* p) {
    return std::uint16_t(std::uint16_t(p[0]) | (std::uint16_t(p[1])<<8));
}
std::uint32_t crc32(const std::uint8_t* p,std::size_t n) {
    std::uint32_t c=0xffffffffu;
    for(std::size_t i=0;i<n;++i) {
        c ^= p[i];
        for(int bit=0;bit<8;++bit) c=(c>>1)^((c&1)?0xedb88320u:0u);
    }
    return c^0xffffffffu;
}
bool decode(std::string_view s,std::u32string& out) {
    out.clear();
    for(std::size_t i=0;i<s.size();) {
        auto c=static_cast<unsigned char>(s[i++]);
        std::uint32_t cp=0; int more=0; std::uint32_t minimum=0;
        if(c<0x80) cp=c;
        else if((c&0xe0)==0xc0) { cp=c&0x1f;more=1;minimum=0x80; }
        else if((c&0xf0)==0xe0) { cp=c&0x0f;more=2;minimum=0x800; }
        else if((c&0xf8)==0xf0) { cp=c&7;more=3;minimum=0x10000; }
        else return false;
        for(int j=0;j<more;++j) {
            if(i>=s.size()) return false;
            auto next=static_cast<unsigned char>(s[i++]);
            if((next&0xc0)!=0x80) return false;
            cp=(cp<<6)|(next&0x3f);
        }
        if(cp<minimum || cp>0x10ffff || (cp>=0xd800&&cp<=0xdfff)) return false;
        out.push_back(static_cast<char32_t>(cp));
    }
    return true;
}
bool normalize(std::string_view s,std::u32string& out) {
    if(!decode(s,out)) return false;
    static constexpr std::u32string_view punctuation=U"，。！？、；：‘’“”（）【】《》,.!?;:'\"()[]<>-—_";
    std::size_t used=0;
    for(auto c:out) {
        if(c>=0xff01&&c<=0xff5e) c-=0xfee0;
        if(c==U' '||c==U'\t'||c==U'\r'||c==U'\n'||c==0x3000||punctuation.find(c)!=punctuation.npos) continue;
        if(c>=U'A'&&c<=U'Z') c+=32;
        out[used++]=c;
    }
    out.resize(used);
    return true;
}
bool contains_any(const std::u32string& q,std::string_view list) {
    std::size_t begin=0;
    while(begin<list.size()) {
        auto end=list.find('|',begin);
        if(end==list.npos) end=list.size();
        std::u32string part;
        if(normalize(list.substr(begin,end-begin),part)&&!part.empty()&&q.find(part)!=q.npos) return true;
        begin=end+1;
    }
    return false;
}
int dice(const std::u32string& a,const std::u32string& b) {
    if(a==b) return 1000;
    if(a.size()<2||b.size()<2) return 0;
    std::array<bool,256> used{};
    int hits=0;
    for(std::size_t i=0;i+1<a.size();++i) {
        for(std::size_t j=0;j+1<b.size();++j) {
            if(!used[j]&&a[i]==b[j]&&a[i+1]==b[j+1]) { used[j]=true; ++hits; break; }
        }
    }
    return 2000*hits/static_cast<int>(a.size()+b.size()-2);
}
} // namespace

bool Catalog::load(const std::uint8_t* data,std::size_t size,std::string_view role,std::string_view locale) {
    count_=0;version_=0;
    if(!data||size<20||size>max_catalog_bytes) return false;
    if(std::string_view(reinterpret_cast<const char*>(data),4)!="ATKB"||u16(data+4)!=1) return false;
    const auto count=u16(data+6);
    const auto version=u32(data+8);
    if(!count||count>max_records||!version||u32(data+12)!=size-20||u32(data+16)!=crc32(data+20,size-20)) return false;
    std::size_t offset=20;
    auto field=[&](std::string_view& s) {
        if(offset+2>size) return false;
        auto length=u16(data+offset);offset+=2;
        if(length>2048||offset+length>size) return false;
        s=std::string_view(reinterpret_cast<const char*>(data+offset),length);offset+=length;
        std::u32string check;
        return decode(s,check);
    };
    std::string_view actual_role,actual_locale;
    if(!field(actual_role)||!field(actual_locale)||actual_role!=role||actual_locale!=locale) return false;
    bool has_fallback=false;
    for(std::size_t i=0;i<count;++i) {
        Record r;
        if(!field(r.id)||!field(r.pattern)||!field(r.text)||!field(r.audio_id)||
           !field(r.required_any)||!field(r.forbidden)||!field(r.kind)) return false;
        if((r.kind!="answer"&&r.kind!="fallback")||r.id.empty()||r.audio_id.empty()) return false;
        if(r.kind=="answer"&&(r.pattern.empty()||r.pattern.size()>256)) return false;
        has_fallback|=r.kind=="fallback";
        records_[i]=r;
    }
    if(offset!=size||!has_fallback) return false;
    count_=count;version_=version;
    return true;
}
Match Catalog::match(std::string_view input,int confidence) const {
    if(!count_||input.size()>256) return {nullptr,0,0,"invalid_input"};
    if(confidence<650||confidence>1000) return {nullptr,0,0,"low_asr_confidence"};
    std::u32string q;
    if(!normalize(input,q)) return {nullptr,0,0,"invalid_input"};
    if(q.empty()) return {nullptr,0,0,"empty_input"};
    std::array<std::pair<const Record*,int>,max_records> best{};
    std::size_t used=0;
    for(std::size_t i=0;i<count_;++i) {
        const auto& r=records_[i];
        if(r.kind!="answer") continue;
        std::u32string pattern;
        if(!normalize(r.pattern,pattern)) continue;
        if(q!=pattern&&contains_any(q,"不要|不想|不是|没有|别|不要再")) continue;
        if(!r.required_any.empty()&&!contains_any(q,r.required_any)) continue;
        if(!r.forbidden.empty()&&contains_any(q,r.forbidden)) continue;
        int score=dice(q,pattern);
        std::size_t n=0;
        while(n<used&&best[n].first->id!=r.id) ++n;
        if(n==used) best[used++]={&r,score};
        else if(score>best[n].second) best[n]={&r,score};
    }
    if(!used) return {};
    std::sort(best.begin(),best.begin()+static_cast<std::ptrdiff_t>(used),[](auto a,auto b) {
        return a.second!=b.second ? a.second>b.second : a.first->id<b.first->id;
    });
    int score=best[0].second,second=used>1?best[1].second:0;
    if(score<700) return {nullptr,score,second,"below_threshold"};
    if(score-second<120) return {nullptr,score,second,"ambiguous"};
    return {best[0].first,score,second,"local_match"};
}
const Record* Catalog::fallback(std::uint32_t sequence) const {
    std::size_t total=0;
    for(std::size_t i=0;i<count_;++i) if(records_[i].kind=="fallback") ++total;
    if(!total) return nullptr;
    auto selected=static_cast<std::size_t>(sequence)%total;
    for(std::size_t i=0;i<count_;++i) if(records_[i].kind=="fallback"&&selected--==0) return &records_[i];
    return nullptr;
}
Match Catalog::match_intent(std::string_view id,int confidence) const {
    if(confidence<650||confidence>1000) return {nullptr,0,0,"low_asr_confidence"};
    for(std::size_t i=0;i<count_;++i) {
        if(records_[i].kind=="answer"&&records_[i].id==id) return {&records_[i],confidence,0,"local_intent"};
    }
    return {nullptr,0,0,"unknown_intent"};
}
} // namespace hybrid
