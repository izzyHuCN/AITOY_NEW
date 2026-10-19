#include "hybrid/catalog.hpp"
#include "audio_index.hpp"
#include "pcm_index.hpp"
#include "playback.h"
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <cstdio>
#include <string>
#include <cstring>
#include <cmath>
#ifdef HYBRID_SPEECH
#include "speech.h"
static constexpr const char *app_version="0.3.2";
static bool voice_ready;
#else
static constexpr const char *app_version="0.2.1";
#endif

extern const std::uint8_t catalog_start[] asm("_binary_hybrid_catalog_start");
extern const std::uint8_t catalog_end[] asm("_binary_hybrid_catalog_end");
extern const std::uint8_t recordings_start[] asm("_binary_hybrid_recordings_start");
extern const std::uint8_t recordings_end[] asm("_binary_hybrid_recordings_end");
// The factory bundle is immutable build-time data; network pack activation remains disabled.
static hybrid::Catalog catalog;
extern const std::uint8_t pcm_start[] asm("_binary_hybrid_pcm_start");
extern const std::uint8_t pcm_end[] asm("_binary_hybrid_pcm_end");
static bool playback_ready;

// Serial console helper: read an optional decimal value such as "wake=350".
static int parse_value(std::string_view text,std::string_view key) {
    auto position=text.find(key);
    if(position==std::string_view::npos) return -1;
    position+=key.size();
    int value=0;
    bool digits=false;
    while(position<text.size() && text[position]>='0' && text[position]<='9') {
        value=value*10+(text[position]-'0');
        ++position;
        digits=true;
    }
    return digits?value:-1;
}

static void miccheck() {
    if (!playback_ready) {ESP_LOGE("HYBRID", "MIC_END rc=NOT_READY"); return;}
    ESP_LOGI("HYBRID", "MIC_BEGIN seconds=60 rate=16000 gain=24 raw_audio_saved=NO asr=NOT_INSTALLED");
    int16_t samples[320];
    for (int second=0;second<60;++second) {
        double sum=0, squares=0;
        unsigned peak=0, saturated=0;
        for (int frame=0;frame<50;++frame) {
            if (microphone_read(samples,320)!=ESP_OK) {ESP_LOGE("HYBRID", "MIC_END rc=READ_FAILED"); return;}
            for (int16_t value:samples) {
                sum+=value; squares+=static_cast<double>(value)*value;
                unsigned magnitude=value<0?-static_cast<int>(value):value;
                if (magnitude>peak) peak=magnitude;
                if (magnitude>=32760) saturated++;
            }
        }
        double mean=sum/16000.0;
        double ac=std::sqrt(std::fmax(0,squares/16000.0-mean*mean));
        ESP_LOGI("HYBRID", "MIC_METER second=%d ac_rms=%.2f mean=%.2f peak=%u clipped=%u",second,ac,mean,peak,saturated);
    }
    ESP_LOGI("HYBRID", "MIC_END rc=ESP_OK");
}

static void play(std::string_view id) {
    if (!playback_ready) {ESP_LOGE("HYBRID", "playback unavailable"); return;}
    for (const auto& clip:pcm_index) {
        if (clip.id==id && clip.offset+clip.size<=static_cast<std::size_t>(pcm_end-pcm_start)) {
            ESP_LOGI("HYBRID", "PLAY_START id=%.*s pcm_bytes=%u", static_cast<int>(id.size()), id.data(), static_cast<unsigned>(clip.size));
            esp_err_t rc=playback_pcm(pcm_start+clip.offset, clip.size);
            ESP_LOGI("HYBRID", "PLAY_END rc=%s", esp_err_to_name(rc));
#ifdef HYBRID_SPEECH
            if (voice_ready) speech_after_playback();
#endif
            return;
        }
    }
    ESP_LOGE("HYBRID", "PCM clip not found");
}

extern "C" void app_main() {
    bool valid=catalog.load(catalog_start,static_cast<std::size_t>(catalog_end-catalog_start),"rabbit_r26","zh");
    ESP_LOGI("HYBRID", "isolated version=%s cloud=DISABLED",app_version);
    if(!valid) {
        ESP_LOGE("HYBRID", "factory catalog rejected; network remains disabled");
        return;
    }
    ESP_LOGI("HYBRID", "factory version=%lu records=%u catalog_bytes=%u object_bytes=%u internal_free=%u",
        static_cast<unsigned long>(catalog.version()),static_cast<unsigned>(catalog.count()),
        static_cast<unsigned>(catalog_end-catalog_start),static_cast<unsigned>(sizeof(catalog)),
        static_cast<unsigned>(heap_caps_get_free_size(MALLOC_CAP_INTERNAL)));
    esp_err_t audio_rc=playback_init();
    playback_ready=audio_rc==ESP_OK;
    ESP_LOGI("HYBRID", "audio_init=%s", esp_err_to_name(audio_rc));
    ESP_LOGI("HYBRID", "embedded_recording_bytes=%u playback_adapter=PCM16_FLASH",
        static_cast<unsigned>(recordings_end-recordings_start));
    // Deterministic routing smoke test, then optional typed UTF-8 serial input.
    auto first=catalog.match("你是谁");
    ESP_LOGI("HYBRID", "SELFTEST route=%s score=%d audio_ready=%d",first.record?"A_LOCAL":"A_FALLBACK",first.score,playback_ready);
#ifdef HYBRID_SPEECH
    voice_ready=playback_ready && speech_init();
    ESP_LOGI("HYBRID", "VOICE_INIT ready=%d",voice_ready);
    if (voice_ready) {play("boot");speech_arm();}
#endif
    char input[258]{};
    std::uint32_t fallback_sequence=0;
    while(true) {
#ifdef HYBRID_SPEECH
        if (voice_ready) {
            if (const char *intent=speech_poll()) {
                if (std::string_view(intent)=="@wake") play("wake");
                else {
                    auto match=catalog.match_intent(intent,speech_confidence());
                    auto row=match.record?match.record:catalog.fallback(fallback_sequence++);
                    if (row) {
                        ESP_LOGI("HYBRID","VOICE_ROUTE route=%s intent=%s",match.record?"A_LOCAL":"A_FALLBACK",intent);
                        play(row->audio_id);
                    }
                }
            }
        }
#endif
        if(fgets(input,sizeof(input),stdin)) {
            if(!std::strchr(input,'\n')&&std::strlen(input)==sizeof(input)-1) {
                int next;
                while((next=getchar())!='\n'&&next!=EOF) {}
                ESP_LOGW("HYBRID","oversized typed input discarded");
                continue;
            }
            std::string_view query(input);
            while(!query.empty()&&(query.back()=='\r'||query.back()=='\n')) query.remove_suffix(1);
            if(query=="@status") {
                ESP_LOGI("HYBRID", "STATUS version=%s factory_version=%lu records=%u catalog_bytes=%u recordings_bytes=%u object_bytes=%u cloud=DISABLED playback=%s mic=%s pcm_bytes=%u",
                    app_version,
                    static_cast<unsigned long>(catalog.version()),static_cast<unsigned>(catalog.count()),
                    static_cast<unsigned>(catalog_end-catalog_start),static_cast<unsigned>(recordings_end-recordings_start),
                    static_cast<unsigned>(sizeof(catalog)),playback_ready?"PCM_READY":"FAILED",playback_ready?"ADC_READY":"FAILED",static_cast<unsigned>(pcm_end-pcm_start));
#ifdef HYBRID_SPEECH
                ESP_LOGI("HYBRID","ASR_STATUS mode=FINITE_CN ready=%d",voice_ready);
#else
                ESP_LOGI("HYBRID","ASR_STATUS mode=NOT_INSTALLED");
#endif
                continue;
            }
            if(query=="@play:boot") {play("boot"); continue;}
#ifdef HYBRID_SPEECH
            if(query.substr(0,6)=="@gate:") {
                speech_gate_configure(parse_value(query,"wake="),parse_value(query,"q="));
                continue;
            }
            if(query=="@gate") {speech_gate_log(); continue;}
            if(query=="@always:1") {speech_set_always(true); continue;}
            if(query=="@always:0") {speech_set_always(false); continue;}
            if(query=="@listen") {if(voice_ready){speech_arm();play("wake");} continue;}
#endif
            if(query=="@miccheck") {miccheck(); continue;}
            auto match=query.substr(0,8)=="@intent:" ? catalog.match_intent(query.substr(8)) : catalog.match(query);
            auto row=match.record?match.record:catalog.fallback(fallback_sequence++);
            if(row) {
                std::size_t audio_bytes=0;
                for(const auto& clip:hybrid_audio_index) {
                    if(clip.id==row->audio_id&&clip.offset+clip.size<=static_cast<std::size_t>(recordings_end-recordings_start)) audio_bytes=clip.size;
                }
                ESP_LOGI("HYBRID", "route=%s reason=%s answer=%.*s audio_id=%.*s score=%d audio_bytes=%u playback=PCM16_FLASH",
                    match.record?"A_LOCAL":"A_FALLBACK",match.reason,
                    static_cast<int>(row->id.size()),row->id.data(),
                    static_cast<int>(row->audio_id.size()),row->audio_id.data(),match.score,static_cast<unsigned>(audio_bytes));
                play(row->audio_id);
            }
        }
#ifdef HYBRID_SPEECH
        vTaskDelay(pdMS_TO_TICKS(1));
#else
        vTaskDelay(pdMS_TO_TICKS(20));
#endif
    }
}
