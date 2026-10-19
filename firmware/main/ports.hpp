#pragma once
#include <cstddef>
#include <cstdint>
#include <string_view>

// Stable integration boundary; this standalone entry does not activate hardware.
namespace hybrid::ports {
struct Recognition {
    std::string_view text;       // Optional: a platform with genuine local transcription.
    std::string_view intent_id;  // Optional: a finite-command recognizer such as MultiNet.
    int confidence_milli;
    std::uint32_t turn_generation;
};
struct RecordedAudio {
    std::string_view id;
    const std::uint8_t* bytes;
    std::size_t size;
    std::string_view codec;
};
class Playback {
public:
    virtual ~Playback()=default;
    virtual bool play(RecordedAudio audio,std::uint32_t generation)=0;
    virtual void stop(std::uint32_t generation)=0;
};
// A recognized intent maps to a catalog answer ID, not to an arbitrary ASR string.
// Real playback, recognition and signed entitlement adapters are not installed here.
} // namespace hybrid::ports
