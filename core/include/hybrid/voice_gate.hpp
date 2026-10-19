#pragma once
#include <cstdint>
#include <limits>

namespace hybrid {
// Prototype wake/answer policy for the finite Chinese voice demo.
// Near-field measurements on the dedicated A944 board (mn5q8_cn, 10-20 cm):
//   wake phrase "sheng dan tu zi" 0.366-0.652, question phrases 0.926-0.963.
// The bundled model's own det_threshold proved ineffective, so this class is the
// only gate; thresholds stay replaceable prototype parameters, not product claims.
class VoiceGate {
public:
    static constexpr int kDefaultWakeSingle=350;
    static constexpr int kDefaultWakePair=250;
    static constexpr int kDefaultQuestion=850;
    static constexpr std::int64_t kDefaultPairUs=3000000;
    static constexpr std::int64_t kDefaultWindowUs=30000000;

    void arm(std::int64_t now) {
        if(now<0 || now>std::numeric_limits<std::int64_t>::max()-window_us_) {
            until_=0;
            return;
        }
        until_=now+window_us_;
    }
    // Runtime tuning hook for the serial console; each value is validated first.
    void configure(int wake_single,int wake_pair,int pair_ms,int question,int window_s) {
        if(wake_single>=0 && wake_single<=1000) wake_single_=wake_single;
        if(wake_pair>=0 && wake_pair<=1000) wake_pair_=wake_pair;
        if(wake_pair_>wake_single_) wake_pair_=wake_single_;
        if(pair_ms>=0 && pair_ms<=60000) pair_us_=static_cast<std::int64_t>(pair_ms)*1000;
        if(question>=0 && question<=1000) question_=question;
        if(window_s>0 && window_s<=300) window_us_=static_cast<std::int64_t>(window_s)*1000000;
    }
    int wake_single() const {return wake_single_;}
    int wake_pair() const {return wake_pair_;}
    int pair_ms() const {return static_cast<int>(pair_us_/1000);}
    int question() const {return question_;}
    int window_s() const {return static_cast<int>(window_us_/1000000);}

    int accept(int id,int confidence,int different_runner_up,std::int64_t now) {
        if(now<0 || confidence<0 || confidence>1000 || different_runner_up>1000 ||
           (different_runner_up>=0 && confidence-different_runner_up<120)) {
            return 0;
        }
        if(id==100) {
            if(confidence>=wake_single_) {
                pending_=0;
                arm(now);
                return until_?100:0;
            }
            if(confidence>=wake_pair_) {
                if(pending_ && now>=pending_at_ && now-pending_at_<=pair_us_) {
                    pending_=0;
                    arm(now);
                    return until_?100:0;
                }
                pending_=1;
                pending_at_=now;
                return 0;
            }
            pending_=0;
            return 0;
        }
        pending_=0;
        if(id<1 || id>7 || confidence<question_ || now>=until_) return 0;
        arm(now);
        return until_?id:0;
    }
    // Always-listening demo fallback: answers need the high confidence but no wake window.
    int accept_unwindowed(int id,int confidence,int different_runner_up) const {
        if(confidence<0 || confidence>1000 || different_runner_up>1000 ||
           (different_runner_up>=0 && confidence-different_runner_up<120)) {
            return 0;
        }
        return (id>=1 && id<=7 && confidence>=question_)?id:0;
    }
private:
    int wake_single_=kDefaultWakeSingle;
    int wake_pair_=kDefaultWakePair;
    std::int64_t pair_us_=kDefaultPairUs;
    int question_=kDefaultQuestion;
    std::int64_t window_us_=kDefaultWindowUs;
    std::int64_t until_=0;
    std::int64_t pending_at_=0;
    int pending_=0;
};
}
