export type Shape = 'oval' | 'round' | 'square' | 'oblong' | 'heart' | 'diamond' | 'triangle';
export type Texture = 'straight' | 'wavy' | 'curly' | 'coily';
export type Length = 'shaved' | 'very_short' | 'short' | 'medium' | 'long';
export type Pref = 'low-maintenance' | 'professional' | 'trendy' | 'short' | 'longer-top';

export interface Style {
  slug: string; name: string; category: 'fade' | 'modern' | 'afro' | 'classic'; description: string;
  image: string; image_kind: 'photo' | 'illustration'; image_credit: { author: string; license: string; url: string } | null;
  fade_type: string; fade_height: string; fade_text: string; sides_text: string; top_mm: [number, number]; sides_mm: [number, number];
  face_shapes: Record<Shape, number>; textures: Record<Texture, number>; min_length_mm: number; hairline_note: string;
  maintenance: 'low' | 'medium' | 'high'; visit_weeks: [number, number]; routine: string; products: string[]; barber_instructions: string; tags: Pref[];
}
export interface Confirmed { face_shape?: Shape; texture?: Texture; length?: Length; hairline?: 'full' | 'receding' | 'unsure' }
export interface Analysis {
  measurements: {
    ratios: Record<string, number>; relative: Record<'length' | 'forehead' | 'jaw' | 'chin' | 'jaw_angle', number>;
    approx_mm: { face_length: number; face_width: number; forehead: number; cheekbones: number; jaw: number };
    length_from: string; chin: string; jawline: string; photo_quality: number;
  };
  hair: {
    hairline: { visible: boolean; shape: string; note: string }; texture: Texture | null; texture_confidence: number; length: Length | null;
    top_mm: number | null; side_mm: number | null; density: string | null; density_note: string;
  };
  face_shape: Shape; shape_probabilities: Record<Shape, number>; confidence: number; uncertain: boolean;
  warnings: { code: string; message: string }[]; confirmed: Confirmed;
}
export interface Session {
  id: string; photo_url: string; width: number; height: number; status: 'uploaded' | 'analysed' | 'failed'; expires_at: string;
  tryon_consent: boolean; analysis: Analysis | null; outline?: [number, number][];
}
export interface Rec {
  slug: string; rank: number; score: number; months: number; breakdown: Record<string, number>; explanation: string;
  texture: Texture; texture_fit: string; style: Style;
}
export interface Recs { top: Rec[]; scores: Record<string, number> }
export interface Job {
  id: string; session_id: string; style: string; status: 'queued' | 'running' | 'succeeded' | 'failed'; stage: string;
  options: { edge?: string; colour?: string }; error: string | null; error_code: string | null; url: string | null; created_at: string; ahead?: number;
}
export interface Saved { id: string; preview_url: string | null; options: Job['options']; created_at: string; tryon_id: string | null; style: Style }
export interface Me { id: string; email: string | null; guest: boolean; preferences: Pref[]; retention_hours: number }
export interface Config {
  auth_mode: 'local' | 'supabase'; supabase_url: string; supabase_anon_key: string;
  tryon: { ready: boolean; run_in_request: boolean; provider: string | null; guest_limit: number; user_limit: number };
  max_upload_mb: number; retention_hours: number; consent_version: string;
}
