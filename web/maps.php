<?php
declare(strict_types=1);

// The two Eichenwalde files use the same Workshop map name, so give them
// distinct labels in the list.
const MAP_VARIANTS = [
    'eichenwalde_halloween' => 'Eichenwalde (Halloween)',
    'eichenwalde_rework_2026' => 'Eichenwalde (2026 rework)',
];
const DEFAULT_MAP = 'practice_range';

function project_root(): string
{
    return dirname(__DIR__);
}

function script_path(string $slug, int $teamSize): string
{
    $folder = $teamSize === 5 ? '/dist/maps/' : '/dist/6v6/maps/';
    return project_root() . $folder . $slug . '.txt';
}

function map_exists(string $slug): bool
{
    return preg_match('/^[a-z0-9_]+$/', $slug) === 1
        && is_file(script_path($slug, 5))
        && is_file(script_path($slug, 6));
}

/**
 * Return map slug => label, sorted by label. Only maps that have both a
 * 5v5 and a 6v6 script in dist/ are included.
 *
 * @return array<string, string>
 */
function map_catalog(): array
{
    $maps = [];
    $files = glob(project_root() . '/navmeshes/*.json') ?: [];
    foreach ($files as $file) {
        $data = json_decode((string) file_get_contents($file), true);
        if (!is_array($data)) {
            continue;
        }
        $slug = isset($data['slug']) && is_string($data['slug'])
            ? $data['slug']
            : basename($file, '.json');
        if (!map_exists($slug)) {
            continue;
        }
        $label = MAP_VARIANTS[$slug] ?? ($data['map'] ?? $data['name'] ?? $slug);
        $maps[$slug] = (string) $label;
    }
    uasort($maps, static fn(string $a, string $b): int => strcasecmp($a, $b));
    return $maps;
}
