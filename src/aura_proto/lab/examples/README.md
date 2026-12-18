# Demonstration data

The software license applies to code. Each dataset retains its own terms.

## Palmer penguins

Horst AM, Hill AP and Gorman KB (2020), [palmerpenguins](https://allisonhorst.github.io/palmerpenguins/). Data collected by Kristen Gorman and Palmer Station LTER. [CC0](https://creativecommons.org/publicdomain/zero/1.0/). We represent missing NA fields as empty cells in this [simplified CSV](https://raw.githubusercontent.com/allisonhorst/palmerpenguins/main/inst/extdata/penguins.csv). Original SHA-256 f204db2c753b0937caac3cb35258562c14f073e4bbc76be24b4c51ce22767a93. Use species as the outcome. The 344 rows illustrate a new input to the application. Species distributions differ across islands. A random split cannot establish generalization to unseen islands.

## Phishing indicators

Mohammad R and McCluskey L (2012), [Phishing Websites](https://doi.org/10.24432/C51W2X), UCI Machine Learning Repository. The [OpenML 4534](https://www.openml.org/d/4534) record also credits Fadi Thabtah. [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). No endorsement implied. The CSV is a modified copy sampled without replacement from the version 1 ARFF with pandas random_state 8173, limited to 3,000 rows and returned to source order. It contains 30 categorical indicators and the supplied Result field. It contains no live links. Use the in-app preset or set every input to categorical. This source appears in the pilot evaluation. The demo uses all features as decision requests, unlike the capped research benchmark, so the numbers can differ. It cannot measure protection from present-day threats.

## Other example

The Wine classification table is loaded from the installed [scikit-learn package](https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_wine.html) without internet access. Source [UCI Wine](https://archive.ics.uci.edu/dataset/109/wine). Target class distinguishes three cultivars by chemical measurements. The workbench uses the 178 rows as a numerical classification test.
