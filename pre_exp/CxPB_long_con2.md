**You can test this with regression, but first clarify the outcome:** you initially describe *willingness to pay more*, whereas the item you provide measures *willingness to work extra hours for a leader*. These are different constructs. If you have only the extra-hours item, you cannot test the stated willingness-to-pay hypothesis. The models below assume you have an actual continuous willingness-to-pay variable called `wtp`.

Also, unless your design supports causal inference, interpret the result as an **association**, rather than an effect.

## 1. Construct the five paired personality dimensions

For each participant, calculate separate self-image and brand-user-image scores for:

- Sincerity: Down-to-earth, Honest, Wholesome, Cheerful
- Excitement: Daring, Spirited, Imaginative, Up-to-date
- Competence: Reliable, Intelligent, Successful
- Sophistication: Upper class, Charming
- Ruggedness: Outdoorsy, Tough

Use the mean of the relevant items. Before doing so, examine whether the proposed factor structure and reliability are adequate for both rating targets. Using Aaker’s attributes does not automatically establish that the measurement model works equally well for self-image and typical-user image.

Do **not** average all 15 attributes into one self-image score and one brand-user-image score: discrepancies on different dimensions could cancel out.

## 2. A direct model for your overall hypothesis

One defensible operationalization of overall incongruence is the **mean squared distance across the five dimensions**:

\[
Q_i=\frac{1}{5}\sum_{k=1}^{5}(S_{ik}-B_{ik})^2,
\]

where \(S_{ik}\) and \(B_{ik}\) are participant \(i\)’s self-image and brand-user-image scores on dimension \(k\).

- \(Q_i=0\): exact congruence.
- Larger \(Q_i\): greater incongruence.

However, willingness to pay might depend on the *levels* of the personality ratings, not just their discrepancy. For example, matching at high competence may differ from matching at low competence. Therefore, include the midpoint of each pair:

\[
M_{ik}=\frac{S_{ik}+B_{ik}}{2}.
\]

A useful regression is:

\[
WTP_i=
\alpha+
\sum_{k=1}^{5}\left(\beta_kM_{ik}+\eta_kM_{ik}^{2}\right)
+\gamma Q_i+\varepsilon_i.
\]

Your hypothesis predicts **\(\gamma<0\)**: greater incongruence is associated with lower willingness to pay, controlling for personality-rating levels.

This model makes substantive assumptions: discrepancies in either direction have the same consequence, and all five dimensions receive equal weight. Squared distance also gives greater weight to large discrepancies.

### R code

Assume your data frame is `dat`, with item names such as `self_honest` and `brand_honest`. Adapt these names to your dataset.

```r
library(sandwich)
library(lmtest)

dimensions <- list(
  sincerity = c("down_to_earth", "honest", "wholesome", "cheerful"),
  excitement = c("daring", "spirited", "imaginative", "up_to_date"),
  competence = c("reliable", "intelligent", "successful"),
  sophistication = c("upper_class", "charming"),
  ruggedness = c("outdoorsy", "tough")
)

# Complete-case analysis for illustration.
# For appreciable missingness, consider an appropriate imputation strategy.
items <- unlist(dimensions, use.names = FALSE)
required <- c("wtp", paste0("self_", items), paste0("brand_", items))

d <- dat[complete.cases(dat[, required]), required, drop = FALSE]

# Use the SAME centering constant for self and brand-user ratings.
# Example: midpoint of a 1–7 response scale. Change as appropriate.
scale_midpoint <- 4

for (k in names(dimensions)) {

  S <- rowMeans(d[, paste0("self_", dimensions[[k]]), drop = FALSE])
  B <- rowMeans(d[, paste0("brand_", dimensions[[k]]), drop = FALSE])

  S <- S - scale_midpoint
  B <- B - scale_midpoint

  d[[paste0("M_", k)]] <- (S + B) / 2
  d[[paste0("D_", k)]] <- S - B

  d[[paste0("M2_", k)]] <- d[[paste0("M_", k)]]^2
  d[[paste0("D2_", k)]] <- d[[paste0("D_", k)]]^2
  d[[paste0("MD_", k)]] <-
    d[[paste0("M_", k)]] * d[[paste0("D_", k)]]
}

ks <- names(dimensions)

# Overall mean squared incongruence
d$incongruence <- rowMeans(d[, paste0("D2_", ks), drop = FALSE])

level_terms <- c(paste0("M_", ks), paste0("M2_", ks))

model_congruence <- lm(
  reformulate(c(level_terms, "incongruence"), response = "wtp"),
  data = d
)

# HC3 heteroskedasticity-robust inference
V <- vcovHC(model_congruence, type = "HC3")
results <- coeftest(model_congruence, vcov. = V)

results

# Hypothesis-relevant coefficient
results["incongruence", ]

# Robust 95% confidence interval
estimate <- coef(model_congruence)["incongruence"]
se <- sqrt(V["incongruence", "incongruence"])
critical <- qt(0.975, df.residual(model_congruence))

c(
  estimate = estimate,
  lower_95 = estimate - critical * se,
  upper_95 = estimate + critical * se
)
```

A negative coefficient with a confidence interval entirely below zero supports your hypothesis **under this operationalization and its assumptions**. Alternatively, define `congruence = -incongruence`; the predicted coefficient would then be positive.

Do not standardize self and brand-user scores separately: doing so changes what counts as a match.

## 3. Prefer polynomial regression/response-surface analysis when the matching claim is central

A distance index imposes a particular relationship rather than establishing that relationship from the data. **Polynomial regression with response-surface analysis is preferable if your central theoretical claim is that matching itself matters.**

Using the midpoint and difference variables above, the less restrictive model is:

\[
WTP_i=\alpha+\sum_{k=1}^{5}
\left[
\beta_{Mk}M_{ik}
+\beta_{Dk}D_{ik}
+\beta_{MMk}M_{ik}^{2}
+\beta_{MDk}M_{ik}D_{ik}
+\beta_{DDk}D_{ik}^{2}
\right]+\varepsilon_i.
\]

Here \(D_{ik}=S_{ik}-B_{ik}\). This is algebraically equivalent to the conventional polynomial specification containing \(S\), \(B\), \(S^2\), \(SB\), and \(B^2\).

Fit it using:

```r
full_terms <- c(
  paste0("M_", ks),
  paste0("D_", ks),
  paste0("M2_", ks),
  paste0("MD_", ks),
  paste0("D2_", ks)
)

model_surface <- lm(
  reformulate(full_terms, response = "wtp"),
  data = d
)

surface_results <- coeftest(
  model_surface,
  vcov. = vcovHC(model_surface, type = "HC3")
)

surface_results
```

### Interpretation

For a given dimension:

- **Negative \(D^2\) coefficient:** willingness to pay curves downward as the discrepancy changes, holding the midpoint constant.
- **Nonzero \(D\) coefficient:** the direction of the discrepancy matters.
- **Nonzero \(MD\) coefficient:** the direction/asymmetry of discrepancy effects changes with the midpoint.

Importantly, **a negative \(D^2\) coefficient alone does not establish that exact congruence maximizes willingness to pay**. For a symmetric maximum at \(D=0\) across midpoint levels, the \(D\) and \(MD\) coefficients must be zero, with the \(D^2\) coefficient negative. Assess these conditions through estimates, uncertainty, and surface plots; nonsignificant asymmetry terms do not prove symmetry.

The simpler distance model is a restricted version of this model: it assumes no directional asymmetry and a common discrepancy penalty across dimensions.

**My recommendation:** prespecify the distance model if your hypothesis genuinely concerns an equally weighted overall congruence score. If you want to make the stronger claim that matching is optimal—and identify which personality dimensions drive that pattern—use the polynomial model and response-surface interpretation. The full five-dimension model has 25 predictors before additional controls, so sample size and statistical power need attention.