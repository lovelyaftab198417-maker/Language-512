export type EngineType = 'madlad' | 'nllb' | 'opus';

export interface LanguageItem {
  id: number;          // Sequential registry index; 0 to 511 when complete
  iso: string;         // ISO 639-3 code (e.g., 'hin', 'eng')
  name: string;        // English display name
  native: string;      // Native script name
  engine: EngineType;  // Routing engine tag
  code: string;        // Model-specific code or HuggingFace repo ID
  pivot: boolean;      // True if English pivot is required
}

export interface LanguageRegistry {
  version: string;
  target_count: number;
  actual_count: number;
  languages: LanguageItem[];
}
