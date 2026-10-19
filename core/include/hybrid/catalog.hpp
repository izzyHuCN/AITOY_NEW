#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <string_view>

namespace hybrid {
constexpr std::size_t max_records = 64;
constexpr std::size_t max_catalog_bytes = 65536;
struct Record {
    std::string_view id, pattern, text, audio_id, required_any, forbidden, kind;
};
struct Match {
    const Record* record = nullptr;
    int score = 0;
    int second_score = 0;
    const char* reason = "no_match";
};
class Catalog {
public:
    bool load(const std::uint8_t* data, std::size_t size,
              std::string_view role, std::string_view locale);
    Match match(std::string_view query, int confidence_milli=1000) const;
    Match match_intent(std::string_view intent_id, int confidence_milli=1000) const;
    const Record* fallback(std::uint32_t sequence) const;
    std::uint32_t version() const { return version_; }
    std::size_t count() const { return count_; }
private:
    std::array<Record,max_records> records_{};
    std::size_t count_=0;
    std::uint32_t version_=0;
};
} // namespace hybrid
