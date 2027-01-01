<?php
declare(strict_types=1);

const DEFAULT_MAP = 'kingsrow';

function project_root(): string
{
    return dirname(__DIR__);
}

function script_path(string $slug, int $teamSize): string
{
    $folder = $teamSize === 5 ? '/dist/maps/' : '/dist/6v6/maps/';
    return project_root() . $folder . $slug . '.txt';
}

function validation_report(): ?array
{
    static $loaded = false;
    static $report = null;
    if ($loaded) {
        return $report;
    }
    $loaded = true;
    $path = project_root() . '/dist/validation.json';
    if (!is_file($path) || !is_readable($path)) {
        return null;
    }
    $data = json_decode((string) file_get_contents($path), true);
    if (!is_array($data) || !isset($data['maps']) || !is_array($data['maps'])) {
        return null;
    }
    $report = $data;
    return $report;
}

/**
 * Return ['partial' => bool, 'missing' => string[]] for one map from the
 * validation report's route_data block.
 *
 * @return array{partial: bool, missing: array<int, string>}
 */
function route_status(string $slug): array
{
    $report = validation_report();
    $data = $report['maps'][$slug]['route_data'] ?? null;
    if (!is_array($data)) {
        return ['partial' => false, 'missing' => []];
    }
    $missingRaw = $data['missing_public_source'] ?? [];
    $missing = [];
    if (is_array($missingRaw)) {
        foreach ($missingRaw as $field) {
            if (is_string($field)) {
                $missing[] = $field;
            }
        }
    }
    return [
        'partial' => ($data['partial'] ?? false) === true,
        'missing' => $missing,
    ];
}

function route_warning(string $slug): string
{
    $status = route_status($slug);
    if (!$status['partial']) {
        return '';
    }
    $labels = [
        'payloadRoute' => 'payload route',
        'objectiveTargets' => 'objective targets',
    ];
    $names = [];
    foreach ($status['missing'] as $field) {
        $names[] = $labels[$field] ?? $field;
    }
    $joined = $names ? implode(' and ', $names) : 'some route targets';
    return "Partial route data: no exact public source for $joined. "
        . 'The script still works, but route checks cover only the targets that exist.';
}

/**
 * Return sorted labels of maps marked partial in the validation report.
 *
 * @return array<int, string>
 */
function partial_map_labels(): array
{
    $report = validation_report();
    if ($report === null) {
        return [];
    }
    $labels = [];
    foreach ($report['maps'] as $slug => $entry) {
        if (!is_array($entry)) {
            continue;
        }
        $data = $entry['route_data'] ?? null;
        if (is_array($data) && ($data['partial'] ?? false) === true) {
            $labels[] = (string) ($entry['label'] ?? $slug);
        }
    }
    usort($labels, static fn(string $a, string $b): int => strcasecmp($a, $b));
    return $labels;
}

function partial_notice(): string
{
    $labels = partial_map_labels();
    if (!$labels) {
        return '';
    }
    $count = count($labels);
    $verb = $count === 1 ? 'map has' : 'maps have';
    return "$count $verb partial route data (missing exact public source): "
        . implode(', ', $labels) . '.';
}

function source_report(): ?array
{
    static $loaded = false;
    static $report = null;
    if ($loaded) {
        return $report;
    }
    $loaded = true;
    $path = project_root() . '/dist/source_status.json';
    if (!is_file($path) || !is_readable($path)) {
        return null;
    }
    $data = json_decode((string) file_get_contents($path), true);
    if (!is_array($data) || !isset($data['maps']) || !is_array($data['maps'])
        || !isset($data['summary']) || !is_array($data['summary'])) {
        return null;
    }
    $report = $data;
    return $report;
}

function source_warning(string $slug): string
{
    $report = source_report();
    if ($report === null) {
        return '';
    }
    $data = $report['maps'][$slug] ?? null;
    if (!is_array($data)) {
        return '';
    }
    $status = $data['status'] ?? '';
    $labels = [
        'STALE' => 'Source may be stale',
        'MISMATCH' => 'Source metadata mismatch',
        'ERROR' => 'Source check failed',
    ];
    if (!is_string($status) || !isset($labels[$status])) {
        return '';
    }
    $names = [];
    $entries = is_array($data['entries'] ?? null) ? $data['entries'] : [];
    foreach ($entries as $entry) {
        if (is_array($entry) && ($entry['status'] ?? '') === $status) {
            $names[] = (string) ($entry['name'] ?? '?');
        }
    }
    $names = array_values(array_unique($names));
    sort($names, SORT_NATURAL | SORT_FLAG_CASE);
    $detail = $names ? ': ' . implode(', ', $names) : '';
    return $labels[$status] . $detail . '. Run python3 check_sources.py to refresh.';
}

function source_notice(): string
{
    $report = source_report();
    if ($report === null) {
        return '';
    }
    $summary = $report['summary'];
    $date = substr((string) ($report['checked_at'] ?? ''), 0, 10);
    if ($date === '') {
        $date = 'unknown date';
    }
    $stale = (int) ($summary['stale'] ?? 0);
    $mismatch = (int) ($summary['mismatch'] ?? 0);
    $errors = (int) ($summary['error'] ?? 0);
    if ($stale > 0 || $mismatch > 0 || $errors > 0) {
        $mismatchWord = $mismatch === 1 ? 'mismatch' : 'mismatches';
        $errorWord = $errors === 1 ? 'error' : 'errors';
        return "Source check ($date): $stale stale, $mismatch $mismatchWord, $errors $errorWord.";
    }
    $ok = (int) ($summary['ok'] ?? 0);
    $live = (int) ($summary['live'] ?? 0);
    $pageWord = $live === 1 ? 'page' : 'pages';
    return "Source check ($date): all recorded sources current ($ok OK, $live live $pageWord).";
}

function map_warning(string $slug): string
{
    $parts = [route_warning($slug), source_warning($slug)];
    return implode(' ', array_filter($parts, static fn(string $part): bool => $part !== ''));
}

function script_status(string $slug, int $teamSize): ?array
{
    $report = validation_report();
    if ($report === null) {
        return null;
    }
    $entry = $report['maps'][$slug]['team_sizes'][(string) $teamSize] ?? null;
    return is_array($entry) ? $entry : null;
}

function map_exists(string $slug): bool
{
    if (preg_match('/^[a-z0-9_]+$/', $slug) !== 1) {
        return false;
    }
    if (!is_file(script_path($slug, 5)) || !is_file(script_path($slug, 6))) {
        return false;
    }
    $s5 = script_status($slug, 5);
    $s6 = script_status($slug, 6);
    return $s5 !== null && $s6 !== null
        && ($s5['valid'] ?? false) === true
        && ($s6['valid'] ?? false) === true;
}

/**
 * Return map slug => label, sorted by label. Only maps that have both a
 * valid 5v5 and 6v6 script in dist/ and validation.json are included.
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
        $maps[$slug] = (string) ($data['map'] ?? $data['name'] ?? $slug);
    }
    uasort($maps, static fn(string $a, string $b): int => strcasecmp($a, $b));
    return $maps;
}
