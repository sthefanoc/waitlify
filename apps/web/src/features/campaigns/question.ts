export const types = {
  short_text: 'Short text',
  long_text: 'Long text',
  single_choice: 'Single choice',
  multiple_choice: 'Multiple choice',
  boolean: 'Yes or no',
};
export interface Visible {
  id?: string;
  max_length?: number | null;
  kind: keyof typeof types;
  label: string;
  description: string;
  required: boolean;
  options: string[];
}
