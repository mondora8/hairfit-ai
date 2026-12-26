import type { Length, Pref, Shape, Texture } from './types';

export const SHAPES: Record<Shape, string> = { oval: 'Oval', round: 'Round', square: 'Square', oblong: 'Rectangle / oblong', heart: 'Heart', diamond: 'Diamond', triangle: 'Triangle' };
export const TEXTURES: Record<Texture, string> = { straight: 'Straight', wavy: 'Wavy', curly: 'Curly', coily: 'Coily' };
export const LENGTHS: Record<Length, string> = { shaved: 'Shaved', very_short: 'Very short (under 1 cm)', short: 'Short (1 to 4 cm)', medium: 'Medium (4 to 10 cm)', long: 'Long (over 10 cm)' };
export const PREFS: Record<Pref, string> = { 'low-maintenance': 'Low maintenance', professional: 'Professional', trendy: 'Trendy', short: 'Short', 'longer-top': 'Longer on top' };
export const CATEGORIES = { fade: 'Fades', modern: 'Modern', afro: 'African and natural', classic: 'Classic and short' } as const;
export const cm = ([a, b]: [number, number]) => `${a / 10} to ${b / 10} cm`;
export const weeks = ([a, b]: [number, number]) => `every ${a} to ${b} weeks`;
export const upkeep = { low: 'Low upkeep', medium: 'Medium upkeep', high: 'High upkeep' };
export const RETENTION: Record<number, string> = { 1: '1 hour', 24: '1 day', 168: '7 days', 720: '30 days' };
