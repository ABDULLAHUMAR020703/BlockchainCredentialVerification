import os
import numpy as np
import matplotlib.pyplot as plt

# Get the directory where the script is located
base_dir = os.path.dirname(os.path.abspath(__file__))

# Data
models = ['Random Forest', 'Logistic Regression', 'Decision Tree']
metrics = ['Accuracy', 'Precision', 'Recall', 'F1-score', 'ROC-AUC']

rf_scores = [0.9441, 0.9654, 0.6286, 0.7614, 0.8847]
lr_scores = [0.9267, 0.8788, 0.5615, 0.6852, 0.8492]
dt_scores = [0.9391, 0.9070, 0.6362, 0.7478, 0.8574]

cm_rf = np.array([[12822, 48],
                  [791, 1339]])

# Styling setup
plt.rcParams['figure.facecolor'] = 'white'
plt.rcParams['axes.facecolor'] = 'white'
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.size'] = 12
plt.rcParams['axes.spines.top'] = False
plt.rcParams['axes.spines.right'] = False

# Colors (Shades of blue)
color_rf = '#08519c'
color_lr = '#3182bd'
color_dt = '#9ecae1'

# ==========================================
# 1. Model Comparison Bar Chart
# ==========================================
fig, ax = plt.subplots(figsize=(10, 6))

x = np.arange(len(metrics))
width = 0.25

rects1 = ax.bar(x - width, rf_scores, width, label='Random Forest', color=color_rf)
rects2 = ax.bar(x, lr_scores, width, label='Logistic Regression', color=color_lr)
rects3 = ax.bar(x + width, dt_scores, width, label='Decision Tree', color=color_dt)

ax.set_ylabel('Score', fontweight='bold')
ax.set_title('Model Performance Comparison', fontweight='bold', pad=20)
ax.set_xticks(x)
ax.set_xticklabels(metrics, fontweight='bold')
ax.legend(loc='lower center', bbox_to_anchor=(0.5, -0.2), ncol=3, frameon=False)
ax.set_ylim(0, 1.15)

def autolabel(rects):
    for rect in rects:
        height = rect.get_height()
        ax.annotate(f'{height:.4f}',
                    xy=(rect.get_x() + rect.get_width() / 2, height),
                    xytext=(0, 5),
                    textcoords="offset points",
                    ha='center', va='bottom', fontsize=10, rotation=90, color='#333333')

autolabel(rects1)
autolabel(rects2)
autolabel(rects3)

plt.tight_layout()
out_path1 = os.path.join(base_dir, 'model_comparison.png')
plt.savefig(out_path1, dpi=300, bbox_inches='tight', facecolor='white')
plt.close()

# ==========================================
# 2. Confusion Matrix Heatmap
# ==========================================
fig, ax = plt.subplots(figsize=(6, 6))

im = ax.imshow(cm_rf, interpolation='nearest', cmap='Blues')

ax.set_xticks(np.arange(cm_rf.shape[1]))
ax.set_yticks(np.arange(cm_rf.shape[0]))
ax.set_xticklabels(['Predicted Negative', 'Predicted Positive'], fontweight='bold')
ax.set_yticklabels(['Actual Negative', 'Actual Positive'], fontweight='bold')

plt.setp(ax.get_xticklabels(), rotation=0, ha="center", rotation_mode="anchor")

labels = [['True Negative', 'False Positive'],
          ['False Negative', 'True Positive']]

thresh = cm_rf.max() / 2.
for i in range(cm_rf.shape[0]):
    for j in range(cm_rf.shape[1]):
        text_color = "white" if cm_rf[i, j] > thresh else "black"
        cell_text = f"{labels[i][j]}\n\n{cm_rf[i, j]}"
        ax.text(j, i, cell_text, ha="center", va="center", color=text_color, fontweight='bold', fontsize=12)

ax.set_title('Confusion Matrix (Random Forest)', fontweight='bold', pad=20)

plt.tight_layout()
out_path2 = os.path.join(base_dir, 'confusion_matrix.png')
plt.savefig(out_path2, dpi=300, bbox_inches='tight', facecolor='white')
plt.close()

# ==========================================
# 3. Precision vs Recall Plot
# ==========================================
recalls = [0.6286, 0.5615, 0.6362]
precisions = [0.9654, 0.8788, 0.9070]
model_colors = [color_rf, color_lr, color_dt]

fig, ax = plt.subplots(figsize=(8, 6))

for i, model in enumerate(models):
    ax.scatter(recalls[i], precisions[i], color=model_colors[i], s=150, label=model, zorder=3, edgecolors='black', linewidths=0.5)
    
    xytext_offset = (10, -5) if model != 'Random Forest' else (-10, 10)
    ha_align = 'left' if model != 'Random Forest' else 'right'
    
    ax.annotate(model, (recalls[i], precisions[i]), 
                xytext=xytext_offset, textcoords='offset points', 
                fontweight='bold', color=model_colors[i], ha=ha_align)

ax.set_xlabel('Recall', fontweight='bold')
ax.set_ylabel('Precision', fontweight='bold')
ax.set_title('Precision vs Recall', fontweight='bold', pad=20)

ax.set_xlim(0.54, 0.66)
ax.set_ylim(0.85, 0.98)

ax.spines['top'].set_visible(False)
ax.spines['right'].set_visible(False)

plt.tight_layout()
out_path3 = os.path.join(base_dir, 'precision_recall.png')
plt.savefig(out_path3, dpi=300, bbox_inches='tight', facecolor='white')
plt.close()
