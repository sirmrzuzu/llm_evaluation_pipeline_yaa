There is an important inconsistency to resolve first: you initially describe **willingness to pay more for the brand**, but later describe the outcome as agreement with **“If my leader asked me, I would work extra hours.”** These are different constructs. The latter cannot test a hypothesis about willingness to pay.

Below, I assume you have a continuous **willingness-to-pay measure**. If the extra-hours item is actually your outcome, the same statistical framework can be used, but the hypothesis and interpretation must concern willingness to work extra hours instead.

## 1. Recommended approach

Your hypothesis concerns **agreement between two sets of ratings**, rather than whether either set of ratings is high. Therefore, the analysis should distinguish:

- **Congruence:** How similar are self-image and brand-user image?
- **Image level:** Are both images rated high or both rated low?

A defensible, parsimonious analysis is a **regression with a prespecified discrepancy-based congruence measure, controlling for image levels**. This can also be understood as a constrained polynomial regression. A more flexible polynomial model can subsequently assess whether its assumptions are reasonable.

### Construct five comparable dimension scores

For each participant, calculate separate self-image and brand-user-image means for:

| Dimension | Attributes |
|---|---|
| Sincerity | Down-to-earth, Honest, Wholesome, Cheerful |
| Excitement | Daring, Spirited, Imaginative, Up-to-date |
| Competence | Reliable, Intelligent, Successful |
| Sophistication | Upper class, Charming |
| Ruggedness | Outdoorsy, Tough |

Before averaging, examine whether the proposed dimensions are adequately supported in your sample and measured comparably for self-image and brand-user image. Aaker’s proposed structure should not automatically be assumed to fit both applications.

Using five dimension scores gives each dimension equal weight. Using all 15 attributes directly would instead give more weight to dimensions represented by more attributes. These represent different operationalizations, so choose before examining the outcome.

## 2. Define congruence and specify the regression

Let \(S_{id}\) and \(B_{id}\) denote participant \(i\)’s self-image and brand-user-image scores on dimension \(d\).

Define:

\[
C_i=-\frac{1}{5}\sum_{d=1}^{5}(S_{id}-B_{id})^2.
\]

Here:

- \(C_i=0\) indicates perfect agreement across the five dimension scores.
- More negative values indicate greater discrepancy.
- Thus, **higher values indicate greater congruence**.

This operationalizes congruence at the **dimension level**; it does not require agreement on every individual attribute within a dimension.

Also define the average image level for each dimension:

\[
M_{id}=\frac{S_{id}+B_{id}}{2}.
\]

Estimate:

\[
WTP_i =
\beta_0+\beta_C C_i
+\sum_{d=1}^{5}\gamma_d M_{id}
+\sum_{d=1}^{5}\eta_d M_{id}^{2}
+\varepsilon_i.
\]

The level terms allow willingness to pay to depend on whether the two images are jointly high or jointly low, independently of their discrepancy.

Your directional hypothesis becomes:

\[
H_0:\beta_C\leq 0
\qquad\text{versus}\qquad
H_1:\beta_C>0.
\]

A positive coefficient means that smaller discrepancies are associated with greater willingness to pay, holding average image levels constant.

**Important assumptions:** This model imposes a symmetric discrepancy penalty—self-image exceeding brand-user image has the same consequence as the reverse—and equal weighting of discrepancies across the five dimensions.

## 3. R code

Assume:

- One row per participant.
- The data frame is named `dat`.
- The outcome is `wtp`.
- Attribute columns use prefixes `self_` and `brand_`, for example, `self_honest` and `brand_honest`.
- Both sets of ratings use the same response scale.

```r
# install.packages(c("sandwich", "lmtest"))

library(sandwich)
library(lmtest)

# Attribute membership
dimensions <- list(
  sincerity = c(
    "down_to_earth", "honest", "wholesome", "cheerful"
  ),
  excitement = c(
    "daring", "spirited", "imaginative", "up_to_date"
  ),
  competence = c(
    "reliable", "intelligent", "successful"
  ),
  sophistication = c(
    "upper_class", "charming"
  ),
  ruggedness = c(
    "outdoorsy", "tough"
  )
)

# Replace with the midpoint of your actual response scale.
# Example: 4 for a 1–7 scale; 3 for a 1–5 scale.
scale_midpoint <- 4

# Compute dimension scores and center both images at the SAME value.
# na.rm = FALSE means a dimension score is missing if an item is missing.
# Adopt a justified missing-data/scoring strategy for your actual study.
for (d in names(dimensions)) {

  self_items  <- paste0("self_", dimensions[[d]])
  brand_items <- paste0("brand_", dimensions[[d]])

  dat[[paste0("S_", d)]] <-
    rowMeans(dat[, self_items, drop = FALSE], na.rm = FALSE) -
    scale_midpoint

  dat[[paste0("B_", d)]] <-
    rowMeans(dat[, brand_items, drop = FALSE], na.rm = FALSE) -
    scale_midpoint

  S <- dat[[paste0("S_", d)]]
  B <- dat[[paste0("B_", d)]]

  dat[[paste0("M_", d)]] <- (S + B) / 2
  dat[[paste0("D2_", d)]] <- (S - B)^2
}

# Higher congruence = smaller squared discrepancies
discrepancy_columns <- paste0("D2_", names(dimensions))

dat$congruence <- -rowMeans(
  dat[, discrepancy_columns, drop = FALSE],
  na.rm = FALSE
)

# Mean image levels and their squared terms
mean_terms <- paste0("M_", names(dimensions))
mean_squared_terms <- paste0("I(", mean_terms, "^2)")

model_formula <- reformulate(
  c("congruence", mean_terms, mean_squared_terms),
  response = "wtp"
)

# Explicitly define the complete-case analysis sample.
# Multiple imputation may be preferable if missingness is substantial.
needed <- c(
  "wtp", "congruence", mean_terms,
  paste0("S_", names(dimensions)),
  paste0("B_", names(dimensions))
)

analysis_dat <- dat[
  complete.cases(dat[, needed, drop = FALSE]),
]

fit <- lm(model_formula, data = analysis_dat)

# HC3 heteroskedasticity-robust standard errors
V <- vcovHC(fit, type = "HC3")
coeftest(fit, vcov. = V)

# Congruence coefficient and robust inference
b  <- coef(fit)["congruence"]
se <- sqrt(V["congruence", "congruence"])
z  <- b / se

# Large-sample robust tests and confidence interval
results <- data.frame(
  estimate = unname(b),
  robust_SE = unname(se),
  CI_lower = unname(b - qnorm(.975) * se),
  CI_upper = unname(b + qnorm(.975) * se),
  p_two_sided = unname(2 * pnorm(-abs(z))),
  p_one_sided_positive = unname(pnorm(z, lower.tail = FALSE))
)

results
```

Use the one-sided test only if the directional test was specified before examining the results. Otherwise, report the conventional two-sided test and confidence interval.

Do **not** separately standardize self-image and brand-user-image scores before calculating discrepancies: doing so changes what equality between the two ratings means.

## 4. A more flexible alternative: polynomial regression and response-surface analysis

The preceding model deliberately imposes a particular congruence pattern. If you want to investigate whether the data actually follow that pattern, fit:

\[
WTP_i=\beta_0+
\sum_{d=1}^{5}
\left[
b_{1d}S_{id}
+b_{2d}B_{id}
+b_{3d}S_{id}^{2}
+b_{4d}S_{id}B_{id}
+b_{5d}B_{id}^{2}
\right]+\varepsilon_i.
\]

This allows asymmetric and dimension-specific relationships.

```r
polynomial_terms <- unlist(
  lapply(names(dimensions), function(d) {

    S <- paste0("S_", d)
    B <- paste0("B_", d)

    c(
      S,
      B,
      paste0("I(", S, "^2)"),
      paste0(S, ":", B),
      paste0("I(", B, "^2)")
    )
  })
)

fit_polynomial <- lm(
  reformulate(polynomial_terms, response = "wtp"),
  data = analysis_dat
)

coeftest(
  fit_polynomial,
  vcov. = vcovHC(fit_polynomial, type = "HC3")
)
```

For each dimension, the curvature along the line of incongruence is:

\[
a_{4d}=b_{3d}-b_{4d}+b_{5d}.
\]

A negative value indicates downward curvature as the two images diverge around their common center. However, **negative curvature alone does not establish that willingness to pay is maximized at congruence**. You must also examine the location of the surface’s maximum in the discrepancy direction. Exact symmetric alignment with \(S=B\) requires:

\[
b_{1d}=b_{2d},
\qquad
b_{3d}=b_{5d},
\qquad
a_{4d}<0.
\]

Failure to reject the equality restrictions is not proof that they hold; consider uncertainty and inspect the estimated surfaces.

This full model has 25 predictor terms, so it requires substantially more information than the parsimonious model.

## Bottom line

For a single, prespecified test of **overall five-dimensional congruence**, use the first regression and test whether \(\beta_C>0\), while explicitly acknowledging its symmetric, equally weighted discrepancy assumptions. Use polynomial regression and response-surface analysis if those assumptions are central to your research question or need to be examined.

Finally, unless your design supports causal identification, describe the finding as a **positive association**, not a causal effect.