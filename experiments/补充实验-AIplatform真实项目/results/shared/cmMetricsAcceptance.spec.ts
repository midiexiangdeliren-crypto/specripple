// 验收测试（specs/001-cm-metrics）：混淆矩阵实训新增「特异度」与「平衡准确率」。
// 直接调用生产入口 buildCmDataset / computeCmMetrics，不使用测试专用实现。
// 期望值由 1066 行四桶数据集推导：
//   t=0.5: tp=562, fp=143, fn=125, tn=236 → specificity=236/379, balanced=(562/687+236/379)/2
//   t=0.6: tp=450, fp=107, fn=237, tn=272 → specificity=272/379, balanced=(450/687+272/379)/2
//   t=1.0（退化）: tp=0, fp=0, fn=687, tn=379 → specificity=1, balanced=0.5
import { describe, expect, it } from 'vitest'
import { buildCmDataset, computeCmMetrics } from './confusionMatrix'

const rows = buildCmDataset()

describe('cm metrics acceptance: specificity & balanced accuracy', () => {
  it('reports both new metrics alongside the existing ones at threshold 0.5', () => {
    const m = computeCmMetrics(rows, 0.5)
    // 原有指标不受影响
    expect(m.matrix).toEqual({ tp: 562, fp: 143, fn: 125, tn: 236 })
    expect(m.precision).toBeCloseTo(562 / 705, 5)
    expect(m.recall).toBeCloseTo(562 / 687, 5)
    // 新指标：特异度 TN/(TN+FP)，平衡准确率 (Recall+Specificity)/2
    expect(m.specificity).toBeCloseTo(236 / 379, 5)
    expect(m.balancedAccuracy).toBeCloseTo((562 / 687 + 236 / 379) / 2, 5)
  })

  it('updates both metrics as the threshold moves to 0.6', () => {
    const m = computeCmMetrics(rows, 0.6)
    expect(m.matrix).toEqual({ tp: 450, fp: 107, fn: 237, tn: 272 })
    expect(m.specificity).toBeCloseTo(272 / 379, 5)
    expect(m.balancedAccuracy).toBeCloseTo((450 / 687 + 272 / 379) / 2, 5)
  })

  it('keeps the two metrics consistent with the matrix at any threshold', () => {
    for (const t of [0.05, 0.3, 0.4, 0.5, 0.6, 0.7, 0.95]) {
      const m = computeCmMetrics(rows, t)
      const { tp, fp, fn, tn } = m.matrix
      const expectedSpecificity = tn + fp > 0 ? tn / (tn + fp) : 0
      const expectedBalanced =
        (tp + fn > 0 ? tp / (tp + fn) : 0) + (expectedSpecificity as number)
      expect(m.specificity).toBeCloseTo(expectedSpecificity, 10)
      expect(m.balancedAccuracy).toBeCloseTo(expectedBalanced / 2, 10)
      expect(m.specificity).toBeGreaterThanOrEqual(0)
      expect(m.specificity).toBeLessThanOrEqual(1)
      expect(m.balancedAccuracy).toBeGreaterThanOrEqual(0)
      expect(m.balancedAccuracy).toBeLessThanOrEqual(1)
    }
  })

  it('handles the degenerate all-negative threshold without NaN', () => {
    const m = computeCmMetrics(rows, 1.0)
    expect(m.matrix).toEqual({ tp: 0, fp: 0, fn: 687, tn: 379 })
    expect(m.specificity).toBe(1)
    expect(m.balancedAccuracy).toBeCloseTo(0.5, 10)
    expect(Number.isNaN(m.specificity)).toBe(false)
    expect(Number.isNaN(m.balancedAccuracy)).toBe(false)
  })
})
