#include "hybrid/catalog.hpp"
#include "audio_index.hpp"
#include "esp_log.h"
#include "esp_heap_caps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include <cstdio>
#include <string>
#include <cstring>

extern const std::uint8_t catalog_start[] asm("_binary_hybrid_catalog_start");
extern const std::uint8_t catalog_end[] asm("_binary_hybrid_catalog_end");
extern const std::uint8_t recordings_start[] asm("_binary_hybrid_recordings_start");
extern const std::uint8_t recordings_end[] asm("_binary_hybrid_recordings_end");
// The factory bundle is immutable build-time data; network pack activation remains disabled.
static hybrid::Catalog catalog;

extern "C" void app_main() {
    bool valid=catalog.load(catalog_start,static_cast<std::size_t>(catalog_end-catalog_start),"rabbit_r26","zh");
    ESP_LOGI("HYBRID", "isolated build; cloud disabled; no Wi-Fi, GPIO, microphone or serial flashing helper");
    if(!valid) {
        ESP_LOGE("HYBRID", "factory catalog rejected; network remains disabled");
        return;
    }
    ESP_LOGI("HYBRID", "factory version=%lu records=%u catalog_bytes=%u object_bytes=%u internal_free=%u",
        static_cast<unsigned long>(catalog.version()),static_cast<unsigned>(catalog.count()),
        static_cast<unsigned>(catalog_end-catalog_start),static_cast<unsigned>(sizeof(catalog)),
        static_cast<unsigned>(heap_caps_get_free_size(MALLOC_CAP_INTERNAL)));
    ESP_LOGI("HYBRID", "embedded_recording_bytes=%u playback_adapter=NOT_INSTALLED",
        static_cast<unsigned>(recordings_end-recordings_start));
    // Deterministic routing smoke test, then optional typed UTF-8 serial input.
    auto first=catalog.match("你是谁");
    ESP_LOGI("HYBRID", "SELFTEST route=%s score=%d audio_adapter=NOT_INSTALLED",first.record?"A_LOCAL":"A_FALLBACK",first.score);
    char input[258]{};
    std::uint32_t fallback_sequence=0;
    while(true) {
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
                ESP_LOGI("HYBRID", "STATUS version=0.1.0 factory_version=%lu records=%u catalog_bytes=%u recordings_bytes=%u object_bytes=%u cloud=DISABLED playback=NOT_INSTALLED",
                    static_cast<unsigned long>(catalog.version()),static_cast<unsigned>(catalog.count()),
                    static_cast<unsigned>(catalog_end-catalog_start),static_cast<unsigned>(recordings_end-recordings_start),
                    static_cast<unsigned>(sizeof(catalog)));
                continue;
            }
            auto match=query.substr(0,8)=="@intent:" ? catalog.match_intent(query.substr(8)) : catalog.match(query);
            auto row=match.record?match.record:catalog.fallback(fallback_sequence++);
            if(row) {
                std::size_t audio_bytes=0;
                for(const auto& clip:hybrid_audio_index) {
                    if(clip.id==row->audio_id&&clip.offset+clip.size<=static_cast<std::size_t>(recordings_end-recordings_start)) audio_bytes=clip.size;
                }
                // This is routing evidence, deliberately not a claim that sound was played.
                ESP_LOGI("HYBRID", "route=%s reason=%s answer=%.*s audio_id=%.*s score=%d audio_bytes=%u playback=NOT_INSTALLED",
                    match.record?"A_LOCAL":"A_FALLBACK",match.reason,
                    static_cast<int>(row->id.size()),row->id.data(),
                    static_cast<int>(row->audio_id.size()),row->audio_id.data(),match.score,static_cast<unsigned>(audio_bytes));
            }
        }
        vTaskDelay(pdMS_TO_TICKS(20));
    }
}
