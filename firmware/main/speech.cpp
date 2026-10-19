#include "speech.h"

#include "esp_heap_caps.h"
#include "esp_log.h"
#include "esp_mn_iface.h"
#include "esp_mn_models.h"
#include "esp_mn_speech_commands.h"
#include "esp_timer.h"
#include "hybrid/voice_gate.hpp"
#include "model_path.h"
#include "playback.h"

#include <cmath>

namespace {
constexpr const char *TAG="hybrid_speech";

struct Command {
    int id;
    const char *phrase;
    const char *intent;
};

// Finite prototype vocabulary: seven fixed questions plus one wake phrase.
constexpr Command commands[]={
    {100,"sheng dan tu zi","@wake"},
    {1,"ni shi shui","identity"},
    {1,"jie shao yi xia ni zi ji","identity"},
    {2,"ni de er duo hui fa guang ma","hat"},
    {3,"ni de yan jing liang le ma","light"},
    {4,"ni xi huan chi ji dan ma","eggs"},
    {5,"ni hui yao er duo ma","ears"},
    {6,"ni you ji tiao tui","legs"},
    {7,"ni de bi zi shi she me yan se","nose"},
};

model_iface_data_t *model=nullptr;
const esp_mn_iface_t *mn=nullptr;
srmodel_list_t *srmodels=nullptr;
bool ready=false;
bool always_listen=false;
int last_confidence=0;
int frame_size=0;
int16_t *frame=nullptr;
hybrid::VoiceGate gate;

static int frame_rms() {
    if(!frame || frame_size<=0) return 0;
    double sum=0;
    for(int i=0;i<frame_size;++i) sum+=static_cast<double>(frame[i])*frame[i];
    return static_cast<int>(std::sqrt(sum/frame_size));
}

static const char *intent_of(int id) {
    for(const auto &command:commands) {
        if(command.id==id && id!=100) return command.intent;
    }
    return nullptr;
}
}  // namespace

bool speech_init() {
    if(ready) return true;
    const size_t free_bytes=heap_caps_get_free_size(MALLOC_CAP_SPIRAM);
    ESP_LOGI(TAG,"PSRAM free=%u bytes",static_cast<unsigned>(free_bytes));
    if(free_bytes<2500000) {
        ESP_LOGE(TAG,"PSRAM too small for the speech model");
        return false;
    }
    // The flash model partition must be mmap'ed before create(), otherwise the model
    // loader cannot resolve esp-sr/model/target and blocks. The live name comes from
    // the loaded partition so the app and the flashed srmodels image stay in sync.
    srmodels=esp_srmodel_init("model");
    if(!srmodels) {
        ESP_LOGE(TAG,"model partition unavailable");
        return false;
    }
    char *model_name=esp_srmodel_filter(srmodels,ESP_MN_PREFIX,ESP_MN_CHINESE);
    if(!model_name) {
        ESP_LOGE(TAG,"no chinese multinet in model partition");
        return false;
    }
    mn=esp_mn_handle_from_name(model_name);
    if(!mn) {
        ESP_LOGE(TAG,"model iface missing: %s",model_name);
        return false;
    }
    model=mn->create(model_name,30000);
    if(!model) {
        ESP_LOGE(TAG,"model create failed: %s",model_name);
        return false;
    }
    frame_size=mn->get_samp_chunksize(model);
    if(frame_size<=0 || mn->get_samp_rate(model)!=16000) {
        ESP_LOGE(TAG,"unexpected speech frame size=%d",frame_size);
        mn->destroy(model);
        model=nullptr;
        return false;
    }
    frame=static_cast<int16_t *>(heap_caps_malloc(
        static_cast<size_t>(frame_size)*sizeof(int16_t),MALLOC_CAP_SPIRAM));
    if(!frame) {
        mn->destroy(model);
        model=nullptr;
        return false;
    }
    if(esp_mn_commands_alloc(mn,model)!=ESP_OK) {
        ESP_LOGE(TAG,"command list init failed");
        mn->destroy(model);
        model=nullptr;
        return false;
    }
    for(const auto &command:commands) {
        if(esp_mn_commands_add(static_cast<int>(command.id),command.phrase)!=ESP_OK) {
            ESP_LOGE(TAG,"phrase rejected: %s",command.phrase);
        }
    }
    if(esp_mn_commands_update()!=nullptr) {
        ESP_LOGE(TAG,"command graph update failed");
        return false;
    }
    // The bundled mn5q8 library ignored an early set_det_threshold, so it is applied again
    // after the command graph update; our VoiceGate stays the authoritative, testable policy.
    mn->set_det_threshold(model,.30f);
    ready=true;
    ESP_LOGI(TAG,"READY model=%s frame=%d finite_intents=7 wake=sheng_dan_tu_zi cloud=DISABLED frontend=RAW_NEAR_FIELD_PROTOTYPE",model_name,frame_size);
    ESP_LOGI(TAG,"GATE_CONFIG wake=%d pair=%d pair_ms=%d question=%d window_s=%d",
             gate.wake_single(),gate.wake_pair(),gate.pair_ms(),gate.question(),gate.window_s());
    return true;
}

int speech_confidence() {return last_confidence;}

void speech_arm() {
    gate.arm(esp_timer_get_time());
    ESP_LOGI(TAG,"GATE_ARM wake=%d pair=%d pair_ms=%d question=%d window_s=%d",
             gate.wake_single(),gate.wake_pair(),gate.pair_ms(),gate.question(),gate.window_s());
}

void speech_gate_configure(int wake,int question) {
    gate.configure(wake,-1,-1,question,-1);
    ESP_LOGI(TAG,"GATE_CONFIG wake=%d pair=%d pair_ms=%d question=%d window_s=%d",
             gate.wake_single(),gate.wake_pair(),gate.pair_ms(),gate.question(),gate.window_s());
}

void speech_gate_log() {
    ESP_LOGI(TAG,"GATE_INFO wake=%d pair=%d pair_ms=%d question=%d window_s=%d always=%d",
             gate.wake_single(),gate.wake_pair(),gate.pair_ms(),gate.question(),gate.window_s(),
             always_listen?1:0);
}

void speech_set_always(bool on) {
    always_listen=on;
    ESP_LOGI(TAG,"ALWAYS_LISTEN %d",on?1:0);
}

void speech_after_playback() {
    if(!ready) return;
    for(int i=0;i<16;++i) {
        if(microphone_read(frame,static_cast<size_t>(frame_size))!=ESP_OK) return;
    }
    mn->clean(model);
}

const char *speech_poll() {
    if(!ready || !model) return nullptr;
    if(microphone_read(frame,static_cast<size_t>(frame_size))!=ESP_OK) {
        ESP_LOGE(TAG,"ADC read failed; voice disabled");
        ready=false;
        return nullptr;
    }
    const esp_mn_state_t state=mn->detect(model,frame);
    if(state==ESP_MN_STATE_TIMEOUT) {
        mn->clean(model);
        return nullptr;
    }
    if(state!=ESP_MN_STATE_DETECTED) return nullptr;
    const esp_mn_results_t *result=mn->get_results(model);
    if(!result || result->num<1) return nullptr;
    const int id=result->command_id[0];
    const float score=result->prob[0];
    if(!std::isfinite(score)) return nullptr;
    last_confidence=static_cast<int>(score*1000);
    int runner_up=-1;
    for(int i=1;i<result->num && i<ESP_MN_RESULT_MAX_NUM;++i) {
        if(result->command_id[i]==id || !std::isfinite(result->prob[i])) continue;
        const int other=static_cast<int>(result->prob[i]*1000);
        if(other>runner_up) runner_up=other;
    }
    ESP_LOGI(TAG,"DETECTED command_id=%d confidence=%.3f num=%d rms=%d",id,score,result->num,frame_rms());
    for(int i=1;i<result->num && i<ESP_MN_RESULT_MAX_NUM;++i) {
        ESP_LOGI(TAG,"CANDIDATE rank=%d command_id=%d prob=%.3f",i,result->command_id[i],result->prob[i]);
    }
    ESP_LOGI(TAG,"RESULT_TEXT text=%s raw=%s",result->string,result->raw_string);
    mn->clean(model);
    const std::int64_t now=esp_timer_get_time();
    if(id==100) {
        const int accepted=gate.accept(id,last_confidence,runner_up,now);
        ESP_LOGI(TAG,"GATE wake_accepted=%d different_runner_up=%d",accepted==100?1:0,runner_up);
        return accepted==100?"@wake":nullptr;
    }
    if(always_listen) {
        const int direct=gate.accept_unwindowed(id,last_confidence,runner_up);
        ESP_LOGI(TAG,"GATE always_accepted=%d different_runner_up=%d",direct,runner_up);
        return direct?intent_of(direct):nullptr;
    }
    const int accepted=gate.accept(id,last_confidence,runner_up,now);
    ESP_LOGI(TAG,"GATE accepted=%d different_runner_up=%d",accepted,runner_up);
    return accepted?intent_of(accepted):nullptr;
}
