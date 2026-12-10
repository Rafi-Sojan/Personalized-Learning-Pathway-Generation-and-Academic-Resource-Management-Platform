#include "scoring/scorer.hpp"

#include <algorithm>
#include <iomanip>
#include <locale>
#include <sstream>

namespace scoring {

namespace {
double round_to_hundredths(double value) {
    // Fixed decimal conversion rounds the binary value directly, like Python round(value, 2).
    // Scaling by 100 first can turn a near-half into an exact half.
    std::stringstream decimal;
    decimal.imbue(std::locale::classic());
    decimal << std::fixed << std::setprecision(2) << value;
    decimal >> value;
    return value;
}
}  // namespace

Score Scorer::score(const ConceptInput& concept) const {
    // Lower prerequisite readiness scales down the score without hiding the concept.
    const double gap = std::max(0.0, 100.0 - concept.progress);
    const double readiness = concept.prerequisite_ready ? 1.0 : 0.25;
    // Python rounds the product to double before adding the difficulty term.
    const volatile double weighted_gap = gap * 0.6;
    return {concept.id, round_to_hundredths((concept.difficulty * 20.0 + weighted_gap) * readiness)};
}

std::vector<Score> Scorer::rank(std::vector<ConceptInput> concepts) const {
    std::vector<Score> scores;
    scores.reserve(concepts.size());
    for (const auto& concept : concepts) scores.push_back(score(concept));
    std::stable_sort(scores.begin(), scores.end(), [](const Score& left, const Score& right) {
        return left.value > right.value;
    });
    return scores;
}

}  // namespace scoring
