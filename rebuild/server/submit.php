<?php
/** Snow.ca form receiver, PHP 8.1+. Never expose the private directory through the web server. */
declare(strict_types=1);
namespace SnowForms;

ini_set('display_errors', '0');
umask(0077);
header('Content-Type: application/json; charset=UTF-8');
header('Cache-Control: no-store');
header('X-Content-Type-Options: nosniff');
header('X-Robots-Tag: noindex, nofollow');

const MIB = 1048576;
const TYPES = ['quote', 'notify', 'contact'];
const OPTIONS = [
    'en' => [
        'property_type' => [
            'Residential — driveway + walkways', 'Residential — multi-unit / condo',
            'Commercial — single site', 'Commercial — portfolio (5+ sites)',
            'Institutional (school, hospital, government)', 'Municipal contract / RFP',
        ],
        'scope' => [
            'Plowing + salting', 'Plowing + salting + hauling', 'Salting + ice control only',
            'Roof snow removal', 'Sidewalks + accessible paths only', 'Full winter contract (everything)',
            'Equipment purchase or rental', 'Salt and supplies', 'Other service',
        ],
        'frequency' => [
            '', 'Per-storm trigger (≥2 cm)', 'Daily push during winter',
            'Storm-event response (commercial)', 'Custom — tell us in notes',
        ],
    ],
    'fr' => [
        'property_type' => [
            'Résidentiel — entrée + trottoirs', 'Résidentiel — multilogement / condo',
            'Commercial — un site', 'Commercial — portefeuille (5+ sites)',
            'Institutionnel (école, hôpital, gouvernement)', 'Contrat municipal / appel d’offres',
        ],
        'scope' => [
            'Déneigement + épandage', 'Déneigement + épandage + transport',
            'Épandage et contrôle du verglas seulement', 'Déneigement de toiture',
            'Trottoirs et chemins accessibles seulement', 'Contrat hivernal complet (tout)',
            'Achat ou location d’équipement', 'Sel et fournitures', 'Autre service',
        ],
        'frequency' => [
            '', 'Déclencheur par tempête (≥2 cm)', 'Passage quotidien en hiver',
            'Réponse événement tempête (commercial)', 'Personnalisé — précisez dans les notes',
        ],
    ],
];

function respond(int $status, string $code = '', array $fields = []): never
{
    global $fr;
    [$en, $francais] = match ($code) {
        'invalid' => ['Please review the highlighted fields.', 'Veuillez vérifier les champs indiqués.'],
        'images' => [
            'Choose up to five JPEG, PNG or WebP photos, each 5 MB or smaller.',
            'Choisissez au plus cinq photos JPEG, PNG ou WebP de 5 Mo chacune ou moins.',
        ],
        'size' => ['The upload is too large. Try smaller files.', 'Envoi trop volumineux. Essayez de plus petits fichiers.'],
        'rate_limit' => ['Please wait a few minutes and try again.', 'Veuillez patienter quelques minutes avant de réessayer.'],
        default => ['We could not save your request. Please try again.', 'Impossible d’enregistrer votre demande. Veuillez réessayer.'],
    };
    http_response_code($status);
    echo json_encode($status === 200 ? ['ok' => true] : [
        'ok' => false, 'code' => $code, 'message' => $fr ? $francais : $en, 'fields' => $fields,
    ], JSON_UNESCAPED_UNICODE);
    exit;
}

function input(): array
{
    if (($_SERVER['REQUEST_METHOD'] ?? '') !== 'POST') {
        header('Allow: POST');
        respond(405, 'method');
    }
    $host = strtolower($_SERVER['HTTP_HOST'] ?? '');
    $local = PHP_SAPI === 'cli-server' && preg_match('/^(?:localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/D', $host);
    $https = in_array(strtolower($_SERVER['HTTPS'] ?? ''), ['on', '1'], true);
    $expected = ($https ? 'https://' : 'http://') . $host;
    if ((!$local && (!$https || !in_array($host, ['snow.ca', 'www.snow.ca'], true)))
        || strtolower($_SERVER['HTTP_ORIGIN'] ?? '') !== $expected
        || ($_SERVER['HTTP_SEC_FETCH_SITE'] ?? 'same-origin') !== 'same-origin') {
        respond(403, 'origin');
    }
    $mime = strtolower(trim(explode(';', $_SERVER['CONTENT_TYPE'] ?? '')[0]));
    $length = (int)($_SERVER['CONTENT_LENGTH'] ?? 0);
    if ($length > ($mime === 'multipart/form-data' ? 27 * MIB : 65536)) respond(413, 'size');
    if ($mime === 'application/json') {
        $body = file_get_contents('php://input', false, null, 0, 65537);
        if ($body === false || strlen($body) > 65536) respond(413, 'size');
        $parsed = json_decode($body, false, 8);
        if (!is_object($parsed)) respond(400, 'body');
        $input = (array)$parsed;
    } elseif (in_array($mime, ['multipart/form-data', 'application/x-www-form-urlencoded'], true)) {
        if (!$_POST && !$_FILES && $length > 0) respond(413, 'size');
        $input = $_POST;
    } else {
        respond(415, 'content_type');
    }
    $path = rtrim(explode('?', $_SERVER['REQUEST_URI'] ?? '')[0], '/');
    if (preg_match('~^/api/(quote|contact|notify)$~D', $path, $endpoint)) {
        if (isset($input['kind']) && $input['kind'] !== $endpoint[1]) respond(400, 'body');
        $input['kind'] = $endpoint[1];
    }
    if (($input['website'] ?? '') !== '' || !in_array($input['kind'] ?? null, TYPES, true)) respond(400, 'body');
    return $input;
}

function mailbox(string $value): bool
{
    return strlen($value) <= 254 && !preg_match('/[\x00-\x20\x7f,;"<>]/', $value)
        && filter_var($value, FILTER_VALIDATE_EMAIL) !== false;
}

function phone(string $value): bool
{
    if ($value === '') return true;
    if (!preg_match('/^(\+?[0-9 ().-]+)(?:\s*(?:x|ext\.?|poste)\s*\d{1,7})?$/iD', $value, $parts)) return false;
    $digits = preg_replace('/\D/', '', $parts[1]);
    return (bool)preg_match($value[0] === '+' ? '/^[1-9]\d{7,14}$/D' : '/^1?\d{10}$/D', $digits);
}

/** Keep only the agreed fields. Do not store browsing history, cookies or tracking IDs. */
function validate(array $input): array
{
    $kind = $input['kind'];
    $locale = $input['locale'] ?? null;
    if (!in_array($locale, ['en', 'fr'], true)) respond(422, 'invalid', ['locale']);
    $limits = ['email' => 254, 'page' => 512] + match ($kind) {
        'notify' => ['feature' => 32, 'source' => 256],
        'contact' => ['name' => 120, 'phone' => 40, 'subject' => 200, 'message' => 5000],
        'quote' => [
            'name' => 120, 'phone' => 40, 'property_type' => 100, 'address' => 256, 'city' => 120,
            'postal' => 7, 'scope' => 100, 'frequency' => 100, 'product' => 250, 'notes' => 5000,
        ],
    };
    $lead = ['kind' => $kind, 'locale' => $locale];
    $errors = [];
    foreach ($limits as $key => $max) {
        $raw = $input[$key] ?? '';
        $multiline = $key === 'notes' || $key === 'message';
        if (!is_string($raw) || strlen($raw) > 4 * $max
            || preg_match('/[\p{Cc}\p{Zl}\p{Zp}]/u', $multiline ? str_replace(["\n", "\r", "\t"], '', $raw) : $raw) !== 0) {
            $errors[] = $key;
            continue;
        }
        $v = preg_replace('/^\s+|\s+$/uD', '', $raw);
        $valid = preg_match('/^.{0,' . $max . '}$/usD', $v) && match ($key) {
            'email' => mailbox($v),
            'phone' => phone($v),
            'name', 'city' => preg_match('/\p{L}/u', $v),
            'address' => preg_match('/[\p{L}\p{N}]/u', $v),
            'postal' => preg_match('/^[ABCEGHJKLMNPRSTVXY]\d[ABCEGHJKLMNPRSTVWXYZ][ -]?\d[ABCEGHJKLMNPRSTVWXYZ]\d$/iD', $v),
            'page' => $v === '' || preg_match('~^/(?:[a-z0-9-]+/)*[a-z0-9-]*$~D', $v),
            'property_type', 'scope', 'frequency' => in_array($v, OPTIONS[$locale][$key], true),
            'feature' => in_array($v, ['crew', 'marketplace', 'accounts'], true),
            'source' => preg_match('~^[a-zA-Z0-9/_-]*$~D', $v),
            'notes' => preg_match('/^.{10}/us', $v),
            'message' => $v !== '',
            default => true,
        };
        if (!$valid) $errors[] = $key;
        $lead[$key] = $v;
    }
    if ($errors) respond(422, 'invalid', $errors);
    if ($kind === 'quote') {
        $postal = strtoupper(str_replace([' ', '-'], '', $lead['postal']));
        $lead['postal'] = substr($postal, 0, 3) . ' ' . substr($postal, 3);
        $raw = $input['attribution'] ?? '';
        $campaign = is_string($raw) && strlen($raw) <= 4096 ? json_decode($raw, true, 4) : null;
        // The original client nests campaign tags under "utm". Discard referrers and click IDs.
        $campaign = $campaign['utm'] ?? $campaign;
        foreach (['utm_source', 'utm_medium', 'utm_campaign', 'utm_content', 'utm_term'] as $key) {
            $value = $campaign[$key] ?? '';
            if (is_string($value) && preg_match('~^[\p{L}\p{N} ._-]{1,128}$~uD', $value)) {
                $lead['attribution'][$key] = $value;
            }
        }
    }
    return $lead;
}

/** Check the image header and container ending, including uploads truncated mid-transfer. */
function photoExtension(string $tmp, int $size): ?string
{
    $info = @getimagesize($tmp);
    if (!$info || $info[0] <= 0 || $info[1] <= 0 || $info[0] * $info[1] > 65000000) return null;
    $end = file_get_contents($tmp, false, null, -12, 12);
    if ($info[2] === IMAGETYPE_JPEG && str_ends_with($end, "\xff\xd9")) return 'jpg';
    if ($info[2] === IMAGETYPE_PNG && $end === "\x00\x00\x00\x00IEND\xae\x42\x60\x82") return 'png';
    if ($info[2] === IMAGETYPE_WEBP) {
        $header = file_get_contents($tmp, false, null, 0, 12);
        if ($header === 'RIFF' . pack('V', $size - 8) . 'WEBP') return 'webp';
    }
    return null;
}

/** No client file names, MIME declarations or paths are used for storage. */
function photos(array $input): array
{
    if (array_diff(array_keys($_FILES), ['images']) || ($_FILES && $input['kind'] !== 'quote')) {
        respond(422, 'images', ['images']);
    }
    $file = $_FILES['images'] ?? null;
    $photos = [];
    if ($file !== null) {
        $errors = (array)$file['error'];
        if (!array_is_list($errors) || count($errors) > 5) respond(422, 'images', ['images']);
        foreach ($errors as $i => $error) {
            if ($error === UPLOAD_ERR_NO_FILE) continue;
            if (in_array($error, [UPLOAD_ERR_NO_TMP_DIR, UPLOAD_ERR_CANT_WRITE, UPLOAD_ERR_EXTENSION], true)) {
                throw new \RuntimeException();
            }
            $tmp = ((array)$file['tmp_name'])[$i] ?? '';
            if ($error !== UPLOAD_ERR_OK || !is_string($tmp) || !is_uploaded_file($tmp)
                || !($size = filesize($tmp)) || $size > 5 * MIB) respond(422, 'images', ['images']);
            $extension = photoExtension($tmp, $size);
            if ($extension === null) respond(422, 'images', ['images']);
            $photos[$tmp] = [
                'file' => 'photo-' . ($i + 1) . '.' . $extension,
                'bytes' => $size, 'sha256' => hash_file('sha256', $tmp),
            ];
        }
    }
    if (isset($input['image_count']) && (string)count($photos) !== $input['image_count']) {
        respond(422, 'images', ['images']);
    }
    return $photos;
}

function setting(string $name): string
{
    return (string)(getenv($name) ?: getenv('REDIRECT_' . $name));
}

function privateDirectory(): string
{
    $root = realpath($_SERVER['DOCUMENT_ROOT'] ?? '');
    if (!$root || $root === '/') throw new \RuntimeException();
    $dir = rtrim(setting('SNOW_PRIVATE_DIR'), '/');
    if ($dir === '') {
        // Addon domains can be nested several levels inside the primary site's public_html.
        $home = setting('HOME');
        if (str_contains($root . '/', '/public_html/')) {
            $home = explode('/public_html/', $root . '/', 2)[0];
        } elseif (preg_match('~^(/home\d*/[^/]+)/~', $root, $m)) {
            $home = $m[1];
        }
        if ($home === '' || $home === '/') throw new \RuntimeException();
        $dir = rtrim($home, '/') . '/.snow-ca';
    }
    if (!str_starts_with($dir, '/') || $dir === $root || str_starts_with($dir, $root . '/')
        || str_contains($dir . '/', '/public_html/') || str_contains($dir . '/', '/../')
        || is_link($dir)) throw new \RuntimeException();
    if (!is_dir($dir)) {
        $parent = realpath(dirname($dir));
        if (!$parent || $parent === $root || str_starts_with($parent, $root . '/')
            || str_contains($parent . '/', '/public_html/') || (!@mkdir($dir, 0700) && !is_dir($dir))) {
            throw new \RuntimeException();
        }
    }
    $real = realpath($dir);
    if (!$real || $real === $root || str_starts_with($real, $root . '/')
        || str_contains($real . '/', '/public_html/') || (fileperms($real) & 0777) !== 0700) {
        throw new \RuntimeException();
    }
    return $real;
}

function writeRecord(string $file, array $data): void
{
    $json = json_encode($data, JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES | JSON_THROW_ON_ERROR) . "\n";
    $handle = fopen($file, 'xb');
    if (!$handle) throw new \RuntimeException();
    try {
        if (fwrite($handle, $json) !== strlen($json) || !fflush($handle) || !fsync($handle)) {
            throw new \RuntimeException();
        }
    } finally {
        fclose($handle);
    }
}

/** Serialize duplicate checks and publication to keep concurrent retries from creating two requests. */
function capture(string $dir, array $lead, array $photos): ?string
{
    $path = "$dir/recent.json";
    if (is_link($path) || is_link("$dir/forms.lock")) throw new \RuntimeException();
    $lock = fopen("$dir/forms.lock", 'c');
    if (!$lock || !flock($lock, LOCK_EX)) throw new \RuntimeException();
    $now = time();
    $id = gmdate('Ymd-His', $now) . '-' . bin2hex(random_bytes(12));
    $pending = "$dir/.incoming-$id";
    try {
        $state = is_file($path) ? json_decode(file_get_contents($path), true, 8, JSON_THROW_ON_ERROR) : [];
        $events = array_values(array_filter($state['events'] ?? [], fn($e) => $e['at'] > $now - 600));
        $key = $events ? $state['key'] : bin2hex(random_bytes(32));
        $peer = hash_hmac('sha256', $_SERVER['REMOTE_ADDR'] ?? '', $key);
        $digest = hash_hmac('sha256', json_encode($lead, JSON_THROW_ON_ERROR), $key);
        $count = 0;
        foreach ($events as $event) {
            if ($event['peer'] !== $peer) continue;
            ++$count;
            if ($event['digest'] === $digest && is_file($dir . '/' . $event['id'] . '/request.json')) return null;
        }
        if ($count >= 10 || count($events) >= 120) {
            header('Retry-After: 600');
            respond(429, 'rate_limit');
        }
        if (!mkdir($pending, 0700)) throw new \RuntimeException();
        foreach ($photos as $tmp => $item) {
            $dest = "$pending/" . $item['file'];
            if (!move_uploaded_file($tmp, $dest) || !chmod($dest, 0600)
                || hash_file('sha256', $dest) !== $item['sha256']) throw new \RuntimeException();
        }
        writeRecord("$pending/request.json", ['id' => $id, 'receivedAt' => gmdate('c', $now)] + $lead);
        $events[] = ['at' => $now, 'peer' => $peer, 'digest' => $digest, 'id' => $id];
        writeRecord("$pending/recent.tmp", ['key' => $key, 'events' => $events]);
        if (!rename("$pending/recent.tmp", $path) || !rename($pending, "$dir/$id")) throw new \RuntimeException();
        return $id;
    } finally {
        if (is_dir($pending)) {
            foreach (glob("$pending/*") ?: [] as $part) @unlink($part);
            @rmdir($pending);
        }
        fclose($lock);
    }
}

/** Delivery is optional. Photos stay private, even when the notification enters the mail queue. */
function notifyOperator(string $dir, string $id, array $lead): string
{
    $to = setting('SNOW_RECIPIENT');
    if ($to === '') {
        $path = "$dir/recipient.txt";
        if (!file_exists($path)) return 'capture-only';
        if (!is_file($path) || is_link($path) || filesize($path) > 256 || (fileperms($path) & 0077)) return 'configuration-error';
        $to = trim(file_get_contents($path));
    }
    if (!mailbox($to)) return 'configuration-error';
    $fr = $lead['locale'] === 'fr';
    $title = match ($lead['kind']) {
        'quote' => $fr ? 'Demande de soumission' : 'Quote request',
        'contact' => $fr ? 'Message du site' : 'Contact request',
        'notify' => $fr ? 'Inscription aux avis' : 'Notification signup',
    };
    $subject = "Snow.ca | $title";
    $body = "$subject\nID: $id\n\n";
    foreach ($lead as $key => $value) {
        if (is_string($value) && $value !== '') $body .= "$key: $value\n";
    }
    if ($lead['images']) {
        $body .= $fr ? "\nPhotos dans le dossier privé $id.\n" : "\nPhotos are in the private folder $id.\n";
    }
    $headers = [
        'From' => 'Snow.ca <hello@snow.ca>',
        'Reply-To' => $lead['email'],
        'MIME-Version' => '1.0',
        'Content-Type' => 'text/plain; charset=UTF-8',
        'Content-Transfer-Encoding' => 'base64',
    ];
    return mail($to, $subject, chunk_split(base64_encode($body)), $headers) ? 'queued' : 'failed';
}

$fr = str_starts_with(strtolower($_SERVER['HTTP_ACCEPT_LANGUAGE'] ?? ''), 'fr');
try {
    $input = input();
    $fr = ($input['locale'] ?? '') === 'fr';
    $lead = validate($input);
    $photos = photos($input);
    $lead['images'] = array_values($photos);
    $dir = privateDirectory();
    $id = capture($dir, $lead, $photos);
} catch (\Throwable) {
    respond(503, 'unavailable');
}

// From this point the lead is durable, even if mail() is disabled or the queue fails.
if ($id !== null) {
    try {
        $status = notifyOperator($dir, $id, $lead);
    } catch (\Throwable) {
        $status = 'failed';
    }
    @file_put_contents("$dir/$id/mail-status.txt", $status . "\n", LOCK_EX);
}
respond(200);
