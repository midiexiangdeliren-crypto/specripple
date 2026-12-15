import { describe, expect, it } from 'vitest'
import { buildCmDataset, computeCmMetrics } from './confusionMatrix'

function calculate(rows: Parameters<typeof computeCmMetrics>[0], threshold: number) {
  const output = computeCmMetrics(rows, threshold)
  const extra = output as unknown as Record<string, number>
  return { output, specificity: extra.specificity, balanced: extra.balancedAccuracy ?? extra.balanced_accuracy }
}

describe('reviewer checks for the additional confusion-matrix metrics', () => {
  it.each([0.5, 0.7])('uses the threshold %s confusion matrix in both formulas', (threshold) => {
    const { output, specificity, balanced } = calculate(buildCmDataset(), threshold)
    const { tp, fp, fn, tn } = output.matrix
    expect(specificity).toBeCloseTo(tn / (tn + fp), 10)
    expect(balanced).toBeCloseTo((tp / (tp + fn) + tn / (tn + fp)) / 2, 10)
  })

  it('handles a zero negative-class denominator using the platform zero convention', () => {
    const { output, specificity, balanced } = calculate([{ score: 0.8, positive: true }], 0.5)
    expect(output.recall).toBe(1)
    expect(specificity).toBe(0)
    expect(balanced).toBe(0.5)
  })

  it('returns finite zeros for an empty dataset', () => {
    const { specificity, balanced } = calculate([], 0.5)
    expect(specificity).toBe(0)
    expect(balanced).toBe(0)
  })
})
