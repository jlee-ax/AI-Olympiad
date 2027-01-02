# Week 5 · Clustering and dimensionality reduction

The classroom lesson and required self-study each have their own notebook. Use the PDFs to read the equations and figures. Open the matching notebooks to run examples and write your answers. For offline reading, download the HTML files and open them in a browser.

## Student materials

| Lesson | Topics | Reading | Practice |
|---|---|---|---|
| Classroom · 01–05 | The K-means objective and centroid updates, choosing the number of clusters, orthogonal projection and principal component analysis (PCA) | [PDF](week05_class.pdf) · [HTML](week05_class.html) | [Notebook](week05_class.ipynb) |
| Required self-study · 06–15 | Initialization and standardization, prediction with a limited number of features, neighborhood preservation, density-based clustering, hierarchical clustering and spectral clustering | [PDF](week05_study.pdf) · [HTML](week05_study.html) | [Notebook](week05_study.ipynb) |

**Choosing the number of clusters.** The classroom PDF introduces the elbow method on page 3. The self-study PDF compares two cost curves on pages 5–6. On page 31, you compute the within-cluster sum of squares for each candidate value of K and examine how the cost of adding a centroid affects your choice.

Start each notebook in a fresh kernel and run the cells in order. We tested the notebooks with Python 3.12, NumPy 2.3.5, Matplotlib 3.10.8, scikit-learn 1.8.0 and umap-learn 0.5.11.

## Instructor solutions

| Solutions | Reading | Code |
|---|---|---|
| Classroom · 01–05 | [PDF](week05_class_teacher.pdf) · [HTML](week05_class_teacher.html) | [Notebook](week05_class_teacher.ipynb) |
| Self-study · 06–15 and the exercise on choosing K | [PDF](week05_study_teacher.pdf) · [HTML](week05_study_teacher.html) | [Notebook](week05_study_teacher.ipynb) |

## Review questions

The [review question bank](review/) is separate from exercises 01–15. Its manifest records file paths and cell hashes from the [original three books](https://github.com/jlee-ax/AI-Olympiad/tree/83b79dbd806b57010e86dbb3d1c193ed83f12640/lessons/week05). Use that revision to verify those references.

To check the current materials, run `python tools/lesson.py --week 5 --scope lesson` and `python tools/lesson.py --week 5 --scope review` separately. The combined check looks for the original files in the current directory.
