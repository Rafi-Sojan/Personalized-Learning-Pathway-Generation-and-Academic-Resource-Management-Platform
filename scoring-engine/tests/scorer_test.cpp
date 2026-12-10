#include <iostream>
#include <string>
#include <vector>

#include "scoring/scorer.hpp"

// Check rounded scores and stable tie order in every build configuration.
int main() {
    scoring::Scorer scorer;
    if (scorer.score({"functions", 2, 0.0, true}).value != 100.0) {
        std::cerr << "Expected difficulty 2 and zero progress to score 100\n";
        return 1;
    }
    if (scorer.score({"half-even", 2, 98.125, true}).value != 41.12) {
        std::cerr << "Expected 41.125 to round to 41.12\n";
        return 1;
    }

    std::vector<scoring::ConceptInput> concepts;
    for (int i = 0; i < 32; ++i) {
        concepts.push_back({std::to_string(i), 2, i % 2 == 0 ? 1.667 : 1.666, true});
    }
    const auto ranked = scorer.rank(concepts);
    if (ranked.size() != concepts.size()) {
        std::cerr << "Ranking lost concepts\n";
        return 1;
    }
    for (std::size_t i = 0; i < ranked.size(); ++i) {
        if (ranked[i].id != concepts[i].id || ranked[i].value != 99.0) {
            std::cerr << "Expected tied score 99 in input order at index " << i << '\n';
            return 1;
        }
    }
    return 0;
}
