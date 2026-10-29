# Testing Self-Image Congruence Effects on Willingness to Pay: Polynomial Regression and Response Surface Analysis

Your summed difference score (Σ|D| or ΣD²) is the traditional self-congruity index. Used as the only predictor, however, it cannot show that congruence matters.

The appropriate model is a **polynomial regression with response surface analysis (RSA)**. Your ΣD² model is a nested, constrained special case of it. So you can test H1 and, at the same time, test whether your index is justified.

---

## 1. Why the difference-score model alone is not enough

- **Confounding with the components.** A difference score is a function of the two ratings, so a significant coefficient does not prove a congruence effect.
  - Most people describe themselves favorably (honest, reliable, intelligent).
  - Suppose WTP simply rises with how favorably the typical user is seen. Favorable brand-user images are then automatically closer to the self-image.
  - As a result, ΣD² correlates negatively with WTP even though congruence plays no role.
- **Untested constraints.** Regressing WTP on ΣD² assumes that:
  - (a) self-image and brand-user image have no effect beyond their difference;
  - (b) the level of a match does not matter (matching on "low honest" counts the same as matching on "high honest");
  - (c) the effect is symmetric: the typical user seen "above" oneself is as detrimental as "below", which is debatable given ideal-self/aspirational motives;
  - (d) all 15 attributes are equally important.
  - Σ|D| makes the same assumptions and adds a V-shaped (kinked) penalty.
  - Key sources: Edwards (1993, 1994); Edwards & Parry (1993); for consumer research, Peter, Churchill & Brown (1993).
- **Don't average first.** Averaging the 15 attributes into one self score and one user score would only capture congruence in overall level. Profile mismatches would cancel out.

## 2. The model

Let S_j and B_j be a participant's self-image and brand-user image ratings on attribute j (j = 1…15). Center both at the scale midpoint, using the same constant for both. Because Σ(S−B)² = ΣS² − 2ΣSB + ΣB², your model (A) is a constrained version of model (B):

```
(A) your model:  WTP = γ0 + γ1·Σ(Sj − Bj)² + e                            H1: γ1 < 0
(B) polynomial:  WTP = b0 + b1·ΣSj + b2·ΣBj + b3·ΣSj² + b4·ΣSjBj + b5·ΣBj² + e

(A) = (B) with the constraints  b1 = b2 = 0  and  b3 = b5 = −b4/2
```

Model (B) keeps your aggregation across attributes. Each attribute contributes the same surface f(S,B) = b1S + b2B + b3S² + b4SB + b5B², but the shape of that surface is estimated rather than imposed.

The surface is described by these RSA parameters:

| Parameter | Meaning |
|---|---|
| a1 = b1 + b2 | slope along the line of congruence (LOC, S = B): is matching at high levels better than at low levels? |
| a2 = b3 + b4 + b5 | curvature along the LOC |
| a3 = b1 − b2 | slope along the line of incongruence (LOIC, S = −B): is WTP higher when S > B or when S < B? |
| **a4 = b3 − b4 + b5** | **curvature along the LOIC: the congruence effect** |
| a5 = b3 − b5 | asymmetry/rotation of the surface |
| p10, p11 | intercept and slope of the ridge (first principal axis) |

**H1 is supported** (Humberg, Nestler & Back, 2019) if both conditions hold:
1. **The ridge lies on the LOC.** The CI of p11 contains 1 and the CI of p10 contains 0; this implies a3 ≈ 0 and a5 ≈ 0. In words, WTP is highest where self-image equals brand-user image.
2. **a4 is significantly negative.** WTP decreases as the two images diverge, in either direction.

Your single index (A) is an adequate summary only if, in addition, a1 = a2 = 0. In other words, (A) must not fit worse than (B).

## 3. R code

```r
# install.packages(c("car", "RSA"))
library(car)   # linearHypothesis(), hccm()
library(RSA)   # plotRSA(), RSA()

## ---- 1. Data preparation -----------------------------------------------------
# 'dat' = one row per participant:
#   self_1 ... self_15  self-image ratings
#   user_1 ... user_15  brand-user image ratings (SAME attribute order!)
#   wtp                 "I would pay a premium for this brand."
S <- as.matrix(dat[, paste0("self_", 1:15)])
B <- as.matrix(dat[, paste0("user_", 1:15)])

# Centre BOTH at the SAME value: the scale midpoint (3 on a 1-5 scale, 4 on 1-7).
# Never centre them separately at their own means (this moves the line of congruence).
mid <- 3
Sc <- S - mid
Bc <- B - mid

dat$D2   <- rowSums((Sc - Bc)^2)    # your index (squared differences)
dat$Dabs <- rowSums(abs(Sc - Bc))   # your index (absolute differences)

dat$sS  <- rowSums(Sc)              # components of D2
dat$sB  <- rowSums(Bc)
dat$sS2 <- rowSums(Sc^2)
dat$sSB <- rowSums(Sc * Bc)
dat$sB2 <- rowSums(Bc^2)
all.equal(dat$D2, dat$sS2 - 2 * dat$sSB + dat$sB2)   # TRUE -> D2 model is nested

# Enough incongruence in both directions? (-1: self < user, 0: equal, 1: self > user)
round(prop.table(table(sign(Sc - Bc))), 2)

## ---- 2. Your model, the unconstrained model, and models in between ----------
m_sqd  <- lm(wtp ~ D2,                        data = dat)  # (A) your model; H1: coef < 0
m_rr   <- lm(wtp ~ I(sS + sB) + D2,           data = dat)  # congruence + level effect
m_ssqd <- lm(wtp ~ I(sS - sB) + D2,           data = dat)  # optimum shifted off S = B
m_srr  <- lm(wtp ~ sS + sB + D2,              data = dat)  # both
m_full <- lm(wtp ~ sS + sB + sS2 + sSB + sB2, data = dat)  # (B) unconstrained
m_abs  <- lm(wtp ~ Dabs,                      data = dat)  # absolute-difference index

summary(m_sqd); summary(m_full)

anova(m_sqd, m_full)                 # joint F-test of the 4 constraints of your index
anova(m_sqd, m_rr, m_srr, m_full)    # which constraints fail?
AIC(m_sqd, m_rr, m_ssqd, m_srr, m_full, m_abs)
linearHypothesis(m_full,             # heteroskedasticity-robust version of anova(m_sqd, m_full)
                 c("sS = 0", "sB = 0", "sS2 - sB2 = 0", "sSB + 2*sS2 = 0"),
                 white.adjust = "hc3")

## ---- 3. Response surface parameters -----------------------------------------
surface_pars <- function(fit, terms = c("sS", "sB", "sS2", "sSB", "sB2")) {
  b <- unname(coef(fit)[terms])
  b1 <- b[1]; b2 <- b[2]; b3 <- b[3]; b4 <- b[4]; b5 <- b[5]
  X0  <- (b2 * b4 - 2 * b1 * b5) / (4 * b3 * b5 - b4^2)   # stationary point
  Y0  <- (b1 * b4 - 2 * b2 * b3) / (4 * b3 * b5 - b4^2)
  p11 <- (b5 - b3 + sqrt((b3 - b5)^2 + b4^2)) / b4         # ridge: slope
  p10 <- Y0 - p11 * X0                                      # ridge: intercept
  c(a1 = b1 + b2, a2 = b3 + b4 + b5, a3 = b1 - b2,
    a4 = b3 - b4 + b5, a5 = b3 - b5, p10 = p10, p11 = p11)
}

# (a) t-tests for a1-a5 (linear combinations of b1-b5)
trm <- c("sS", "sB", "sS2", "sSB", "sB2")
L <- rbind(a1 = c(1,  1, 0,  0,  0),
           a2 = c(0,  0, 1,  1,  1),
           a3 = c(1, -1, 0,  0,  0),
           a4 = c(0,  0, 1, -1,  1),
           a5 = c(0,  0, 1,  0, -1))
V   <- vcov(m_full)[trm, trm]         # robust alternative: hccm(m_full, type = "hc3")[trm, trm]
est <- drop(L %*% coef(m_full)[trm])
se  <- sqrt(diag(L %*% V %*% t(L)))
round(cbind(est, se, t = est / se,
            p = 2 * pt(-abs(est / se), df.residual(m_full))), 4)

# (b) percentile-bootstrap CIs for all parameters (needed for p10 and p11)
set.seed(1)
boot_pars <- t(replicate(5000, {
  i <- sample(nrow(dat), replace = TRUE)
  surface_pars(lm(formula(m_full), data = dat[i, ]))
}))
round(cbind(est = surface_pars(m_full),
            t(apply(boot_pars, 2, quantile, c(.025, .975), na.rm = TRUE))), 3)

# (c) plot the surface (contribution of one attribute, others held constant)
b <- unname(coef(m_full)[trm])
plotRSA(x = b[1], y = b[2], x2 = b[3], xy = b[4], y2 = b[5],
        xlim = c(-2, 2), ylim = c(-2, 2),              # 1-5 scale centred at 3
        xlab = "Self-image", ylab = "Brand-user image", zlab = "WTP")

## ---- 4. Equal weights? One surface per Aaker dimension ----------------------
dims <- list(sincerity = 1:4, excitement = 5:8, competence = 9:11,
             sophistication = 12:13, ruggedness = 14:15)
for (d in names(dims)) {
  Sd <- Sc[, dims[[d]], drop = FALSE]; Bd <- Bc[, dims[[d]], drop = FALSE]
  dat[[paste0("sS_",  d)]] <- rowSums(Sd)
  dat[[paste0("sB_",  d)]] <- rowSums(Bd)
  dat[[paste0("sS2_", d)]] <- rowSums(Sd^2)
  dat[[paste0("sSB_", d)]] <- rowSums(Sd * Bd)
  dat[[paste0("sB2_", d)]] <- rowSums(Bd^2)
}
pre   <- c("sS_", "sB_", "sS2_", "sSB_", "sB2_")
m_dim <- lm(reformulate(as.vector(outer(pre, names(dims), paste0)), "wtp"), data = dat)
anova(m_full, m_dim)    # n.s. -> one common surface (equal weights) is adequate (25 predictors: needs a large N)
sapply(names(dims), function(d) round(surface_pars(m_dim, paste0(pre, d)), 3))

## ---- 5. (Optional) standard RSA per dimension with the RSA package ----------
for (d in names(dims)) {
  dat[[paste0("S_", d)]] <- rowMeans(Sc[, dims[[d]], drop = FALSE])
  dat[[paste0("B_", d)]] <- rowMeans(Bc[, dims[[d]], drop = FALSE])
}
r_sinc <- RSA(wtp ~ S_sincerity * B_sincerity, data = dat, out.rm = FALSE,
              models = c("null", "SQD", "RR", "SSQD", "SRR", "full"))
summary(r_sinc)   # b1-b5, a1-a5, p10, p11 with tests
compare(r_sinc)   # is the squared-difference (SQD) model sufficient?
plot(r_sinc)      # repeat for the other dimensions (Holm-correct if testing all five)
```

## 4. Reading the results

Base the test of H1 on `m_full`:

- **H1 supported:** a4 < 0 (significant), and the ridge lies on the LOC.
  - Check this with the bootstrap CIs: p11 includes 1, p10 includes 0, and a3 and a5 are not significant.
  - A non-significant difference is not proof of equality. Convergent evidence helps: `m_sqd` or `m_rr` should have the lowest AIC and should not fit significantly worse than `m_full`.
- **Your index is justified:** if, in addition, `anova(m_sqd, m_full)` is not significant. You can then report γ1, which should be negative because a larger ΣD² means less congruence.
- **Rising ridge (`m_rr`) fits best:** there is a congruence effect plus a level effect (a1 ≠ 0). For example, matching at high levels of the attributes yields higher WTP than matching at low levels.
- **a3 ≠ 0 (`m_ssqd` fits best):** WTP peaks at a systematic discrepancy. With a3 < 0, WTP is highest when the typical user is rated above oneself. This is not the congruence effect stated in H1, but it is interesting for ideal-self congruity.
- **Ridge off the LOC, or a4 not negative:** H1 is not supported, even if γ1 in `m_sqd` is significant. In that case the D² effect is an artifact of the components.
- **`m_dim` fits significantly better than `m_full`:** the congruence effect differs across Aaker dimensions. Report the dimension-specific parameters.
- **Unstable p10:** if the surface is nearly flat along the LOC (a2 ≈ 0), p10 is numerically unstable and its CI becomes very wide. Rely on a3 ≈ 0 and a5 ≈ 0 instead.

## 5. Practical notes

- **Several brands (one per participant):** add `+ factor(brand)` to every model.
  - Brand differences in price level or prestige otherwise confound brand-user image and WTP.
  - `surface_pars()` still works because it extracts coefficients by name.
- **Several brands per participant:** use multilevel RSA (Nestler, Humberg & Schönbrodt, 2019).
  - Example: `lme4::lmer(wtp ~ sS + sB + sS2 + sSB + sB2 + (1|id) + (1|brand), data = dat_long)`.
  - Use `fixef()` instead of `coef()` in `surface_pars()`, and resample participants in the bootstrap.
- **Control variables:** add them to all models.

**References**
- Edwards, J. R. (1993). Problems with the use of profile similarity indices in the study of congruence in organizational research. *Personnel Psychology, 46*, 641–665.
- Edwards, J. R. (1994). The study of congruence in organizational behavior research: Critique and a proposed alternative. *OBHDP, 58*, 51–100.
- Edwards, J. R., & Parry, M. E. (1993). On the use of polynomial regression equations as an alternative to difference scores. *Academy of Management Journal, 36*, 1577–1613.
- Humberg, S., Nestler, S., & Back, M. D. (2019). Response surface analysis in personality and social psychology: Checklist and clarifications for the case of congruence hypotheses. *SPPS, 10*, 409–419.
- Nestler, S., Humberg, S., & Schönbrodt, F. D. (2019). Response surface analysis with multilevel data. *Psychological Methods, 24*, 291–308.
- Peter, J. P., Churchill, G. A., & Brown, T. J. (1993). Caution in the use of difference scores in consumer research. *Journal of Consumer Research, 19*, 655–662.
- Shanock, L. R., et al. (2010). Polynomial regression with response surface analysis. *Journal of Business and Psychology, 25*, 543–554.