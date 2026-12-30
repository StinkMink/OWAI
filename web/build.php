<?php
declare(strict_types=1);

require __DIR__ . '/maps.php';

function fail(int $status, string $message): void
{
    http_response_code($status);
    header('Content-Type: text/plain; charset=utf-8');
    header('Cache-Control: no-store');
    header('X-Content-Type-Options: nosniff');
    echo $message;
    exit;
}

$slug = $_POST['map'] ?? null;
$sizeRaw = $_POST['team_size'] ?? null;
$teamSize = is_string($sizeRaw) && in_array($sizeRaw, ['5', '6'], true)
    ? (int) $sizeRaw
    : 0;
if (!is_string($slug) || !map_exists($slug)) {
    fail(400, 'Pick a map from the list.');
}
if ($teamSize !== 5 && $teamSize !== 6) {
    fail(400, 'Team size must be 5 or 6.');
}

$status = script_status($slug, $teamSize);
if ($status === null || ($status['valid'] ?? false) !== true) {
    fail(400, 'This map script did not pass its checks. Run python3 gen.py --check and upload dist/validation.json.');
}

$path = script_path($slug, $teamSize);
if (!is_file($path) || !is_readable($path)) {
    fail(500, 'The script file is missing.');
}

$elements = (int) ($status['elements'] ?? 0);
$warningList = is_array($status['warnings'] ?? null) ? $status['warnings'] : [];
$routeWarning = route_warning($slug);
if ($routeWarning !== '') {
    $warningList[] = $routeWarning;
}
$sourceWarning = source_warning($slug);
if ($sourceWarning !== '') {
    $warningList[] = $sourceWarning;
}
$warning = preg_replace('/[\x00-\x1F\x7F]+/', ' ', implode('; ', $warningList));
$warning = trim((string) $warning);

$filename = sprintf('human_ai_%s_%dv%d.txt', $slug, $teamSize, $teamSize);
header('Content-Type: text/plain; charset=utf-8');
header('Content-Disposition: attachment; filename="' . $filename . '"');
header('X-Human-AI-Elements: ' . $elements);
header('X-Human-AI-Warning: ' . $warning);
header('X-Human-AI-Valid: 1');
header('Content-Length: ' . filesize($path));
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
readfile($path);
