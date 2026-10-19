#include "hybrid/catalog.hpp"
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

int main(int argc,char** argv) {
    if(argc<4) return 2;
    std::ifstream file(argv[1],std::ios::binary|std::ios::ate);
    if(!file) return 2;
    auto size=file.tellg();
    if(size<0||size>static_cast<std::streamoff>(hybrid::max_catalog_bytes)) return 2;
    std::vector<std::uint8_t> bytes(static_cast<std::size_t>(size));
    file.seekg(0);
    file.read(reinterpret_cast<char*>(bytes.data()),static_cast<std::streamsize>(size));
    hybrid::Catalog catalog;
    if(!file||!catalog.load(bytes.data(),bytes.size(),argv[2],argv[3])) return 3;
    std::string query;
    std::getline(std::cin,query); // UTF-8 stdin avoids Windows ANSI argv conversion.
    int confidence=argc>4?std::stoi(argv[4]):1000;
    auto result=argc>5&&std::string_view(argv[5])=="intent" ? catalog.match_intent(query,confidence) : catalog.match(query,confidence);
    std::cout<<result.reason<<'\t'<<(result.record?result.record->id:std::string_view{})
             <<'\t'<<result.score<<'\t'<<result.second_score<<'\n';
    return 0;
}
