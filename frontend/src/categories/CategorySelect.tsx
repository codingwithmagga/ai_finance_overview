import type { Category } from '../api/categories'
import Select from '../imports/Select'
import { categoryPath } from './conditions'

interface Props {
  label: string
  categories: Category[]
  value: string
  onChange: (value: string) => void
  /** Text of an extra first option with the empty value, if there is one. */
  empty?: string
  /** An extra option between the empty one and the categories. */
  extra?: { value: string; label: string }
  /** Categories that cannot be chosen. */
  exclude?: number[]
  /**
   * Leave out top-level categories that have subcategories, so that a choice
   * is as specific as possible. The current value stays visible regardless.
   */
  leavesOnly?: boolean
  disabled?: boolean
  size?: 'small' | 'medium'
  hideLabel?: boolean
}

/** All categories, each subcategory with its parent in the label. */
export default function CategorySelect({
  categories,
  empty,
  extra,
  exclude = [],
  leavesOnly = false,
  ...props
}: Props) {
  const parents = new Set(categories.map((category) => category.parent_id))
  const hidden = (category: Category) =>
    exclude.includes(category.id) ||
    (leavesOnly &&
      parents.has(category.id) &&
      String(category.id) !== props.value)
  return (
    <Select {...props}>
      {empty !== undefined && <option value="">{empty}</option>}
      {extra && <option value={extra.value}>{extra.label}</option>}
      {categories
        .filter((category) => !hidden(category))
        .map((category) => (
          <option key={category.id} value={category.id}>
            {categoryPath(categories, category.id)}
          </option>
        ))}
    </Select>
  )
}
