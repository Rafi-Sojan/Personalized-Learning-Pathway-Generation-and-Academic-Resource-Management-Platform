#include <cmath>
#include <cstdlib>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "scoring/scorer.hpp"

namespace {
// Validate a complete input row before it participates in ranking.
bool parse_concept(const std::string& line, scoring::ConceptInput& concept) {
    std::istringstream input(line);
    char separator;
    std::string progress;
    int ready;
    if (!std::getline(input, concept.id, '|') || concept.id.empty() ||
        !(input >> concept.difficulty >> separator) || separator != '|' ||
        !std::getline(input, progress, '|') || !(input >> ready) || !(input >> std::ws).eof()) {
        return false;
    }
    const char* begin = progress.c_str();
    char* end;
    concept.progress = std::strtod(begin, &end);
    concept.prerequisite_ready = ready != 0;
    return end != begin && std::isfinite(concept.progress) &&
           progress.find_first_not_of(" \t\r\f\v", end - begin) == std::string::npos;
}
}  // namespace

// Run the demonstration scorer or read pipe-delimited concept rows from standard input.
int main(int argc, char** argv) {
    scoring::Scorer scorer;
    if (argc > 1 && std::string(argv[1]) == "--stdin") {
        std::vector<scoring::ConceptInput> concepts;
        std::string line;
        std::size_t line_number = 0;
        while (std::getline(std::cin, line)) {
            ++line_number;
            if (line.empty() || line == "\r") continue;
            scoring::ConceptInput concept;
            if (!parse_concept(line, concept)) {
                std::cerr << "Invalid scoring record on line " << line_number << '\n';
                return 2;
            }
            concepts.push_back(concept);
        }
        std::cout << std::fixed << std::setprecision(2);
        for (const auto& score : scorer.rank(concepts)) std::cout << score.id << "|" << score.value << '\n';
        return 0;
    }
    const auto scores = scorer.rank({{"control-flow", 2, 35.0, true}, {"functions", 2, 0.0, true}, {"variables", 1, 100.0, true}});
    for (const auto& score : scores) std::cout << score.id << " " << score.value << '\n';
    return 0;
}
