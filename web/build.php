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

$path = script_path($slug, $teamSize);
if (!is_file($path) || !is_readable($path)) {
    fail(500, 'The script file is missing.');
}

$filename = sprintf('human_ai_%s_%dv%d.txt', $slug, $teamSize, $teamSize);
header('Content-Type: text/plain; charset=utf-8');
header('Content-Disposition: attachment; filename="' . $filename . '"');
header('Content-Length: ' . filesize($path));
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
readfile($path);
