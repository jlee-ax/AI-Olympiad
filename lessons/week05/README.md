# Week 5 · Clustering and dimensionality reduction

**Revision 5 (R5)** includes separate notebooks for the classroom lesson and required self-study. Use the PDFs to read the equations and figures. Open the matching notebooks to run examples and write your answers. For offline reading, download the HTML files and open them in a browser.

## Student materials

| Lesson | Topics | Reading | Practice |
|---|---|---|---|
| Classroom · 01–05 | The K-means objective and centroid updates, choosing the number of clusters, orthogonal projection and principal component analysis (PCA) | [PDF](R5/week05_clustering.pdf) · [HTML](R5/week05_clustering.html) | [Notebook](R5/week05_clustering.ipynb) |
| Required self-study · 06–15 | Initialization and standardization, prediction with a limited number of features, neighborhood preservation, density-based clustering, hierarchical clustering and spectral clustering | [PDF](R5/week05_dimension_reduction.pdf) · [HTML](R5/week05_dimension_reduction.html) | [Notebook](R5/week05_dimension_reduction.ipynb) |

**Choosing the number of clusters.** The classroom PDF introduces the elbow method on page 3. The self-study PDF compares two cost curves on pages 5–6. On page 31, you compute the within-cluster sum of squares for each candidate value of K and examine how the cost of adding a centroid affects your choice.

Start each notebook in a fresh kernel and run the cells in order. We tested the notebooks with Python 3.12, NumPy 2.3.5, Matplotlib 3.10.8, scikit-learn 1.8.0 and umap-learn 0.5.11.

## Instructor solutions

| Solutions | Reading | Code |
|---|---|---|
| Classroom · 01–05 | [PDF](R5/week05_class_teacher.pdf) · [HTML](R5/week05_class_teacher.html) | [Notebook](R5/week05_class_teacher.ipynb) |
| Self-study · 06–15 and the exercise on choosing K | [PDF](R5/week05_study_teacher.pdf) · [HTML](R5/week05_study_teacher.html) | [Notebook](R5/week05_study_teacher.ipynb) |

## Review questions and the previous edition

The [review question bank](review/) is separate from exercises 01–15 in the lessons. The three books from the previous edition remain in this directory so the bank's source references still resolve. The [R5 directory](R5/) contains all four revised books.
