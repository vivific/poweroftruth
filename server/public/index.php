<?php
// Rays 7.0.1 v0.15: Android at root, iOS under /ios; shared fixtures.
declare(strict_types=1);
ini_set('display_errors', '0');
const API = '/game_server/api/';
const WEB = '/game_server/webview/transfers/';
const ACCOUNT = ['user_id'=>100001, 'friend_code'=>100100001, 'password'=>'cmF5cy1sb2NhbC1zYXZlIQ=='];
const SESSION_ID = 'rays_shared_install_session_v09_00000000000';
function reply($message, int $status=200, int $error=0): void {
    http_response_code($status);
    header('Content-Type: application/json; charset=utf-8');
    echo json_encode(['error_code'=>$error,'message'=>$message], JSON_UNESCAPED_SLASHES | JSON_UNESCAPED_UNICODE | JSON_THROW_ON_ERROR);
    exit;
}
function fail(string $message, int $status=501): void { reply($message, $status, 1001); }
function read_json(string $file) {
    $raw = file_get_contents($file);
    if ($raw === false) throw new RuntimeException('Cannot read JSON');
    if (substr($raw,0,3) === "\xef\xbb\xbf") $raw=substr($raw,3);
    return json_decode($raw, false, 512, JSON_THROW_ON_ERROR);
}
function valid_route(string $route): bool { return preg_match('~\A[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)+\z~D', $route)===1; }
function origin(string $s): bool { return preg_match('~\Ahttps://[A-Za-z0-9.-]+(?::[0-9]+)?\z~D', $s)===1; }
function uuid4(): string {
    $b=random_bytes(16); $b[6]=chr((ord($b[6]) & 15)|64); $b[8]=chr((ord($b[8]) & 63)|128);
    return vsprintf('%s%s-%s-%s-%s-%s%s%s',str_split(bin2hex($b),4));
}
function identity($v) {
    if (is_array($v)) return array_map('identity',$v);
    if (!is_object($v)) return $v;
    $r=new stdClass(); $profile=property_exists($v,'friend_code')||property_exists($v,'tutorial_flag');
    foreach ($v as $k=>$x) {
        if (in_array($k,['user_id','friend_code'],true)&&is_int($x)) $r->$k=ACCOUNT[$k];
        elseif (is_string($x)&&in_array($k,['password','token','access_token','refresh_token','email','email_address','ad_id','adjust_id','encrypt_key','delete_encrypt_key','link','delete_link'],true)) $r->$k='';
        elseif (is_string($x)&&in_array($k,['name','user_name','player_name'],true)&&($k!=='name'||$profile)) $r->$k='Preservation Test';
        elseif ($k==='message'&&is_string($x)&&$profile) $r->$k='';
        else $r->$k=identity($x);
    }
    return $r;
}
function compatible_type($v,string $type): bool {
    switch($type) {case 'dict':return is_object($v); case 'list':return is_array($v);case 'int':return is_int($v);case 'bool':return is_bool($v);case 'str':return is_string($v);default:return false;}
}
function cookie(): void { setcookie('_session_id',SESSION_ID,['path'=>'/','secure'=>true,'httponly'=>true]); }
try {
    $private=dirname(__DIR__).'/protected/rays701';
    $path=rawurldecode(explode('?',$_SERVER['REQUEST_URI']??'/',2)[0]);
    $method=$_SERVER['REQUEST_METHOD']??'GET';
    $prefix=strncmp($path,'/ios/',5)===0?'/ios':'';
    if ($prefix!=='') $path=substr($path,strlen($prefix));
    if (strncmp($path,API,strlen(API))===0 || strncmp($path,WEB,strlen(WEB))===0) header('Cache-Control: no-store');
    $cfg=read_json($private.'/config.json');
    $base=rtrim($cfg->base??'','/'); $cdn=rtrim($cfg->cdn_url??'','/');
    if (!origin($base)||strpos($base,'YOUR-SITE')!==false) fail('Invalid site configuration',503);
    if (($cfg->reviewed_public_fixtures??false)!==true) fail('Installation service not enabled',503);
    $platform=$prefix==='/ios'?1:2;
    $folder=$platform===1?'iOSHigh':'AndroidHigh';
    $cdnPath=$cfg->cdn_path??'';
    if ($platform===1) {
        if (!is_readable($private.'/ios.json')) fail('iOS CDN not configured',503);
        $ios=read_json($private.'/ios.json');
        $cdn=rtrim($ios->cdn_url??$cdn,'/');
        $cdnPath=$ios->cdn_path??'';
        $base.=$prefix;
    }
    if (!origin($cdn)||!preg_match('~(?:^|/)(public/(\d+)/(\d+)-([A-Za-z0-9_=-]+)/AssetBundlesFolder/'.$folder.')(?:/|$)~',parse_url($cdnPath,PHP_URL_PATH)??'', $match)) fail('Invalid site configuration',503);
    if (strncmp($path,API,strlen(API))===0) {
        if ($method!=='POST') {header('Allow: POST');fail('Method not allowed',405);}
        $route=substr($path,strlen(API)); if (!valid_route($route)) fail('Invalid API route',404);
        if ((int)($_SERVER['CONTENT_LENGTH']??0)>1048576) fail('Request too large',413);
        $raw=file_get_contents('php://input',false,null,0,1048577); if(strlen($raw)>1048576)fail('Request too large',413);
        $body=json_decode($raw); if($body===null)$body=new stdClass();
        if(!is_object($body)||(property_exists($body,'message')&&!is_object($body->message)))fail('Invalid request envelope',400);
        if ($route==='versions/info') reply(['proto_ver'=>(int)$match[2],'platform_type'=>$platform,'asset_version'=>(int)$match[3],'server_url'=>$base,'s3_url'=>$cdn,'update_url'=>$base,'asset_bundle_directory'=>$match[4]]);
        if (in_array($route,['maintenances/check','tutorial_befores/analyze'],true)) reply(new stdClass());
        if ($route==='transfers/transfer_prepare') reply(['transfer_code'=>uuid4(),'transfer_status'=>0]);
        if ($route==='transfers/transfer_complete') reply(ACCOUNT);
        $schemas=read_json($private.'/schema.json');
        $allowed=property_exists($schemas,$route)||$route==='transfers/combine_prepare'||in_array($route,$cfg->extra_routes??[],true);
        if (!$allowed) fail('Unimplemented API; expected fixture: '.$route.'.json');
        $root=realpath($private.'/complete_fixtures');
        if ($root===false) fail('Fixture directory missing',503);
        $file=realpath($root.'/'.$route.'.json');
        if($file===false||!is_file($file)||strncmp($file,$root.DIRECTORY_SEPARATOR,strlen($root)+1)!==0)fail('Unimplemented API; missing fixture: '.$route.'.json');
        $doc=read_json($file);
        $envelope=(is_object($doc)&&property_exists($doc,'error_code')&&property_exists($doc,'message'))?$doc:(object)['error_code'=>0,'message'=>$doc];
        if(property_exists($schemas,$route)) {
            if($envelope->error_code!==0||!is_object($envelope->message)) fail('Invalid fixture: '.$route,500);
            foreach($schemas->$route as $k=>$type) if(!property_exists($envelope->message,$k)||!compatible_type($envelope->message->$k,$type)) fail('Invalid fixture field: '.$route.'/'.$k,500);
        }
        $envelope->message=identity($envelope->message);
        if($route==='users/login')$envelope->message->server_time=time();
        if($route==='users/login'||(property_exists($schemas,$route)&&($_COOKIE['_session_id']??'')!==SESSION_ID))cookie();
        header('Content-Type: application/json; charset=utf-8'); echo json_encode($envelope,JSON_UNESCAPED_UNICODE|JSON_UNESCAPED_SLASHES|JSON_THROW_ON_ERROR);exit;
    }
    if (preg_match('~\A/game_server/webview/transfers/(transfer_start|transfer_exec)/([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})\z~D',$path,$m)) {
        $start=$m[1]==='transfer_start'; $code=strtolower($m[2]);
        if($method!==($start?'GET':'POST'))fail('Method not allowed',405);
        header('Content-Type: text/html; charset=utf-8');
        if($start)echo '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Rays installation</title><h1>Rays offline installation</h1><p>Initialize the shared preservation save. No Bandai Namco account is needed.</p><form method="post" action="'.$prefix.WEB.'transfer_exec/'.$code.'"><button type="submit">Initialize offline save</button></form>';
        else echo '<!DOCTYPE html><html><head><script>window.onload=function(){location.href="uniwebview://transfer.1.'.$code.'";};</script></head><body>Returning to Rays...</body></html>';
        exit;
    }
    if(strncmp($path,'/public/',8)===0) {
        if(!in_array($method,['GET','HEAD'],true))fail('Method not allowed',405);
        $parts=explode('/',substr($path,1));
        foreach($parts as $p)if(in_array($p,['','.','..'],true)||strpos($p,'\\')!==false||preg_match('/[\x00-\x1f\x7f]/',$p))fail('Invalid public CDN path',400);
        header('Location: '.$cdn.'/'.implode('/',array_map('rawurlencode',$parts)),true,307);exit;
    }
    fail('Unimplemented path',404);
} catch(Throwable $e) {error_log('Rays: '.$e->getMessage());fail('Internal server error',500);}
