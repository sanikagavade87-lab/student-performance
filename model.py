"""Train the model: python model.py  (creates model.pkl)"""
import pickle
import numpy as np
from sklearn.tree import DecisionTreeClassifier
from sklearn.model_selection import train_test_split

# Column order: attendance, internal, assignment, study hours, previous marks
rng = np.random.default_rng(42)
n = 5000
X = np.column_stack([rng.uniform(30, 100, n), rng.uniform(10, 100, n),
                     rng.uniform(20, 100, n), rng.uniform(0, 8, n),
                     rng.uniform(20, 100, n)])

def label(a, i, c, h, p):
    score = .25*a + .30*i + .15*c + .20*p + .10*min(h*20, 100)
    if score < 50 or i < 35 or a < 50:
        return "Fail"
    if score >= 65 and a >= 75 and i >= 40:
        return "Pass"
    return "Needs Improvement"

y = [label(*row) for row in X]
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=.2, random_state=42)
model = DecisionTreeClassifier(max_depth=10, random_state=42).fit(X_train, y_train)
print(f"Test accuracy: {model.score(X_test, y_test):.2%}")
with open("model.pkl", "wb") as f:
    pickle.dump(model, f)