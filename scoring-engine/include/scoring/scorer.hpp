#pragma once

#include <vector>

#include "scoring/types.hpp"

namespace scoring {

class Scorer {
public:
    /// Compute priority from difficulty, progress gap, and readiness, rounded to hundredths.
    Score score(const ConceptInput& concept) const;
    /// Rank by descending score, preserving the input order of equal scores.
    std::vector<Score> rank(std::vector<ConceptInput> concepts) const;
};

}  // namespace scoring
