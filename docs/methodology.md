# Statistical methodology

No statistical test is implemented yet. These rules apply to every method that is added.

Column profiles describe one column at a time. They leave out missing values and are calculated with
pandas: the standard deviation divides by n − 1, quartiles are interpolated linearly, and skewness and
excess kurtosis are adjusted for sample size. A value that is not defined is reported as unavailable,
with the reason.

1. **Established implementations.** Use SciPy, Statsmodels or scikit-learn. Test any formula of our
   own against one of them or a published example.
2. **Complete results.** Show hypotheses, statistic, degrees of freedom, p-value, significance
   level, confidence interval, effect size, interpretation and limitations wherever they apply.
3. **Explicit missing data.** The user chooses how missing values are handled. The number of
   excluded rows is part of the result.
4. **No proof.** A non-significant normality test does not establish normality. An association does
   not establish causation.
5. **No verdict from one p-value.** Neither data validity nor the choice of test depends on a single
   preliminary test. Testing assumptions first and then choosing a method by the outcome changes
   the error rates of the second test.
6. **Sample size matters.** Small samples can hide large departures from an assumption, and large
   samples can flag trivial ones. Interpretation must say so.
7. **Independence comes from design.** Durbin-Watson detects first-order serial correlation in
   ordered residuals, not dependence in general.
8. **Outliers are flagged, not removed.**
9. **Reproducibility.** Record configuration, random seeds and package versions with each result.
