## Recommendation

Use **polynomial linear regression with response-surface analysis (RSA)**. This allows you to distinguish:

- whether willingness to pay is associated with **matching** self-image and brand-user image;
- whether it is associated simply with higher scores on particular personality dimensions; and
- whether different directions of mismatch have different associations with willingness to pay.

A regression using a single congruence score is also possible, but it requires additional assumptions about how discrepancies are combined. I provide that simpler, overall test below as well.

With observational measurements, these models test **associations**, not necessarily causal effects.

## 1. Construct five paired dimension scores

For each participant, calculate the mean of the relevant attributes separately for self-image and brand-user image. This gives:

\[
S_{ik}=\text{self-image score},\qquad
B_{ik}=\text{brand-user-image score},
\]

where \(k\) indexes Sincerity, Excitement, Competence, Sophistication, and Ruggedness.

Before averaging, check that the proposed dimensions have acceptable measurement properties and are comparable across self-image and brand-user ratings.

**Do not average all 15 attributes into one overall personality score.** Different personality dimensions are not interchangeable, and mismatches could cancel.

This scoring defines congruence at the **dimension level**. Exact agreement across all 15 individual attributes is a different operationalization and should be used instead if that is what your theory requires.

## 2. Polynomial regression model

A convenient parameterization separates the average personality level from the discrepancy:

\[
M_{ik}=\frac{S_{ik}+B_{ik}}{2}-c_0,
\qquad
D_{ik}=S_{ik}-B_{ik},
\]

where \(c_0\) is a common centering constant, such as the response-scale midpoint. Thus, \(D_{ik}=0\) means perfect congruence.

Estimate:

\[
\boxed{
WTP_i=\alpha+
\sum_{k=1}^{5}
\left[
a_kM_{ik}
+b_kM_{ik}^{2}
+c_kD_{ik}
+d_kM_{ik}D_{ik}
+e_kD_{ik}^{2}
\right]
+\varepsilon_i
}
\]

This is algebraically equivalent to including \(S_k,B_k,S_k^2,S_kB_k,B_k^2\) for each dimension. It assumes that the five dimension-specific surfaces combine additively.

### What would support congruence?

At a fixed average personality level:

- **\(e_k<0\)** means willingness to pay curves downward as discrepancy changes.
- For **exact, symmetric congruence**, the maximum should occur at \(D_k=0\), requiring \(c_k=0\) and \(d_k=0\).

When \(e_k<0\), the fitted maximum along the discrepancy direction is:

\[
D_k^*(M_k)=-\frac{c_k+d_kM_k}{2e_k}.
\]

Therefore, **negative discrepancy curvature alone is not sufficient**: the maximum could occur at a directional mismatch rather than at congruence.

In practice, examine whether the estimated maximum is near zero over the observed range of \(M_k\). Failure to reject \(c_k=d_k=0\) does not establish that these terms are negligible; confidence intervals, equivalence tests, and fitted-surface plots are useful here.

## 3. R code: flexible polynomial model

Assume:

- one row per participant;
- outcome column `wtp`;
- self-image columns such as `self_honest`;
- brand-user-image columns such as `user_honest`;
- missing data have already been handled appropriately.

```r
# install.packages(c("sandwich", "lmtest", "car"))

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

analysis_dat <- dat

# Example: midpoint of a 1–7 response scale.
# Change to 3 for a 1–5 scale.
midpoint <- 4

for (k in names(dimensions)) {

  items <- dimensions[[k]]

  S <- rowMeans(
    analysis_dat[paste0("self_", items)],
    na.rm = FALSE
  )

  B <- rowMeans(
    analysis_dat[paste0("user_", items)],
    na.rm = FALSE
  )

  M <- (S + B) / 2 - midpoint
  D <- S - B

  analysis_dat[[paste0("M_",  k)]] <- M
  analysis_dat[[paste0("M2_", k)]] <- M^2
  analysis_dat[[paste0("D_",  k)]] <- D
  analysis_dat[[paste0("MD_", k)]] <- M * D
  analysis_dat[[paste0("D2_", k)]] <- D^2
}

predictors <- unlist(
  lapply(
    names(dimensions),
    function(k) paste0(c("M_", "M2_", "D_", "MD_", "D2_"), k)
  )
)

fit_full <- lm(
  reformulate(predictors, response = "wtp"),
  data = analysis_dat,
  na.action = na.fail
)

# Heteroskedasticity-robust standard errors
V_full <- sandwich::vcovHC(fit_full, type = "HC3")

lmtest::coeftest(fit_full, vcov. = V_full)
```

Use the same centering constant for both images. **Do not standardize self-image and brand-user-image scores separately**, because that changes what equality means.

### Test negative discrepancy curvature

The following tests \(H_1:e_k<0\) for each dimension. The one-sided direction should be specified before examining results.

```r
curvature_names <- paste0("D2_", names(dimensions))

est <- coef(fit_full)[curvature_names]
se  <- sqrt(diag(V_full))[curvature_names]
df  <- df.residual(fit_full)

curvature_results <- data.frame(
  dimension = names(dimensions),
  estimate = unname(est),
  SE = unname(se),
  CI_low = unname(est - qt(.975, df) * se),
  CI_high = unname(est + qt(.975, df) * se),
  p_negative = unname(pt(est / se, df = df))
)

# Adjustment if making separate claims about the five dimensions
curvature_results$p_Holm <- p.adjust(
  curvature_results$p_negative,
  method = "holm"
)

curvature_results
```

The following joint test evaluates departures from exact symmetry:

```r
symmetry_restrictions <- paste0(
  c(
    paste0("D_", names(dimensions)),
    paste0("MD_", names(dimensions))
  ),
  " = 0"
)

car::linearHypothesis(
  fit_full,
  symmetry_restrictions,
  vcov. = V_full,
  test = "F"
)
```

A significant result rejects the exact symmetry restrictions. A nonsignificant result is **not proof of symmetry**.

## 4. If you want one overall congruence coefficient

Your hypothesis is phrased globally. A direct operationalization is an **equally weighted, negative squared discrepancy score**:

\[
C_i=-\frac{1}{5}\sum_{k=1}^{5}(S_{ik}-B_{ik})^2.
\]

Higher values indicate greater congruence; perfect congruence equals zero.

A parsimonious model is:

\[
\boxed{
WTP_i=\alpha+
\sum_{k=1}^{5}(a_kM_{ik}+b_kM_{ik}^2)
+\theta C_i+\varepsilon_i
}
\]

Your hypothesis becomes:

\[
H_0:\theta\leq0,
\qquad
H_1:\theta>0.
\]

Including the average-level terms helps distinguish congruence from high versus low personality ratings.

```r
analysis_dat$congruence <- -rowMeans(
  analysis_dat[paste0("D2_", names(dimensions))],
  na.rm = FALSE
)

global_predictors <- c(
  paste0("M_", names(dimensions)),
  paste0("M2_", names(dimensions)),
  "congruence"
)

fit_global <- lm(
  reformulate(global_predictors, response = "wtp"),
  data = analysis_dat,
  na.action = na.fail
)

V_global <- sandwich::vcovHC(fit_global, type = "HC3")

global_table <- lmtest::coeftest(
  fit_global,
  vcov. = V_global
)

global_table["congruence", ]

# One-sided test: congruence coefficient > 0
p_positive <- pt(
  global_table["congruence", 3],
  df = df.residual(fit_global),
  lower.tail = FALSE
)

p_positive
```

A positive coefficient with a sufficiently small prespecified one-sided p-value supports the **overall squared-discrepancy hypothesis**, conditional on this model.

However, this is a **restricted response-surface model**: it assumes symmetric mismatch penalties, equal weighting across dimensions, and no dependence of the mismatch penalty on average personality level. These assumptions should come from theory, not be selected because they produce significance.

### Practical choice

- **For a nuanced test of whether matching itself matters:** use the flexible polynomial model and inspect its response surfaces.
- **For one confirmatory overall test:** prespecify the congruence score and use the restricted model, explicitly acknowledging its assumptions.

The flexible model estimates **26 coefficients**, including the intercept, so it requires adequate sample size and sufficient variation in discrepancies. If participants rated multiple brands, the dependence must also be addressed—for example, with participant/brand effects or suitable clustered inference.