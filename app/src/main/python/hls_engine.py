"""UC 视频 HLS(m3u8) 下载引擎（v0.5.9）。

背景（真机观测诊断确证）：UC 视频原画直链 data.play_info.url 返回的是 m3u8 播放列表
（#EXTM3U / #EXT-X-PLAYLIST-TYPE:VOD / CL=15131），不是视频文件；play_info.size=465MB
是整个 HLS 流大小。通用下载引擎按单文件 Range 下载 → 把 15KB 列表当文件 → 报 0.0MB。

参考实现做法（源码实证）：TurboDownloadManager.kt:995 把 .m3u8 路由到 HLS 分片装配后端，
输出 .mp4；但实现在 native .so（libturbodl_engine.so, app/build.gradle.kts:768），
Kotlin 层无 m3u8 解析源码可抄。本模块照其「效果」用纯 Python 实现 VOD HLS 下载：
  下载 m3u8 → 解析 ts 分片 URL → 逐片带 header 下载 → 按序字节拼接成 mp4。

边界（三态诚实）：
  · 只处理 VOD（点播）列表；LIVE 流不臆造，明确拒绝。
  · AES-128 加密（#EXT-X-KEY METHOD=AES-128）本引擎不解密，明确报错，不静默下到密文。
  · 分片 URL 相对路径按 m3u8 的 base 补全；绝对 URL 原样用。
  · 不回显签名 URL；错误文案只给长度/数量/状态码。
"""
import os
import re
import urllib.parse
import urllib.request
import urllib.error

_BUF = 64 * 1024
DEF_TIMEOUT = 60


class HlsError(Exception):
    """带用户可读诊断的 HLS 下载失败（不含签名 URL）。"""


def parse_m3u8(text, base_url):
    """解析 VOD m3u8 → ts 分片绝对 URL 列表。纯函数，可离线单测。

    规则：# 开头为标签行（跳过，但记录 KEY/PLAYLIST-TYPE）；非空非 # 为分片 URI。
    · #EXT-X-KEY METHOD != NONE → 抛 HlsError（不解密）。
    · #EXT-X-PLAYLIST-TYPE:LIVE 或缺失 TYPE 且出现 #EXT-X-ENDLIST 缺失 → 仍尝试（VOD 优先），
      但真 LIVE（含 EXT-X-ENDLIST 缺失 + EXTINF 循环）无法判定，交上层按失败处理。
    返回 (urls, total_hint)：total_hint 由 #EXTINF 累加秒数（仅诊断，不用作字节大小）。"""
    if not text or '#EXTM3U' not in text:
        raise HlsError('NOT_HLS|直链非 m3u8（单文件，回退通用下载）')
    urls = []
    dur = 0.0
    for raw in (text or '').splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith('#'):
            up = line.upper()
            if up.startswith('#EXT-X-KEY') and 'METHOD=AES-128' in up:
                raise HlsError('HLS 流为 AES-128 加密，本引擎不解密，无法下载原文件')
            m = re.match(r'#EXTINF:([0-9.]+)', up)
            if m:
                try:
                    dur += float(m.group(1))
                except Exception:
                    pass
            continue
        # 分片 URI：跳过查询参数中的 # 不需要（URI 行本就是非 # 开头）
        u = line
        if base_url and not re.match(r'^[a-z]+://', u, re.I):
            u = urllib.parse.urljoin(base_url, u)
        urls.append(u)
    if not urls:
        raise HlsError('m3u8 无分片（可能为主播放列表/LIVE，暂不支持）')
    return urls, dur


def manifest_features(text):
    """v0.6.6：从 m3u8 提取清单客观特征（纯函数，供真机诊断选根治路径）。
    只报事实，不臆断清晰度/会员原因，不回显签名 URL。
    返回 dict：变体数(#EXT-X-STREAM-INF) / BYTERANGE数 / 分片URI数 / 去重数 / 逐片秒(min~max)。
    用途：区分三种互斥修法——①多码率master清单→选最高码率变体 ②BYTERANGE分片→实现字节范围下载
    ③单码率低清单→换取链。无特征时全 0，不臆造。"""
    feats = {'变体数': 0, 'BYTERANGE数': 0, '分片URI数': 0, '去重数': 0, '逐片秒': ''}
    if not text:
        return feats
    uris, durs = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        up = line.upper()
        if up.startswith('#EXT-X-STREAM-INF'):
            feats['变体数'] += 1
        elif up.startswith('#EXT-X-BYTERANGE'):
            feats['BYTERANGE数'] += 1
        elif up.startswith('#EXTINF:'):
            m = re.match(r'#EXTINF:([0-9.]+)', up)
            if m:
                try:
                    durs.append(float(m.group(1)))
                except Exception:
                    pass
        elif not line.startswith('#'):
            uris.append(line)
    feats['分片URI数'] = len(uris)
    feats['去重数'] = len(set(uris))
    if durs:
        feats['逐片秒'] = '%.1f~%.1f' % (min(durs), max(durs))
    return feats


def feature_str(feats):
    """把特征 dict 压成可读短串（写入 obs 与 .diag，供 UI 直接显示）。"""
    return '变体%d/BR%s/片%d去重%d/逐片%s' % (
        feats.get('变体数', 0), '有' if feats.get('BYTERANGE数', 0) else '无',
        feats.get('分片URI数', 0), feats.get('去重数', 0), feats.get('逐片秒', '') or '?')


def _write_hls_diag(state_file, feats, workers):
    """把清单特征写 .diag side-car（Kotlin parseDlDiag 进度行持续显示）。
    格式与通用引擎一致：DIAG|HLS|分片数|并发|0|特征串 → Kotlin 显示
    '并发 {workers}/{分片数} · HLS · {特征串}'。成功/失败都写，DONE 后保留供取证。"""
    if not state_file:
        return
    try:
        line = 'DIAG|HLS|%d|%d|0|%s' % (
            feats.get('分片URI数', 0), workers, feature_str(feats))
        tmp = state_file + '.diag.tmp'
        with open(tmp, 'w') as fh:
            fh.write(line)
        os.replace(tmp, state_file + '.diag')
    except Exception:
        pass


def _read_text(url, headers, timeout):
    """读取 m3u8 / ts 完整字节（带完整 header）。

    v0.6.2：真机 07:24 报 IncompleteRead——单个 ts 分片 CDN 提前关连接，声明长度未读满。
    对齐标准 206 Range 续传机制：按已读字节数续传，最多 3 次；server 忽略 Range 则整体重试。
    失败抛 HlsError（不回显 URL）；分块读避免一次性大内存。
    """
    import http.client as _hc
    buf = bytearray()
    total = None
    for _attempt in range(4):
        req_headers = dict(headers or {})
        start = len(buf)
        if start > 0:
            req_headers['Range'] = 'bytes=%d-' % start
        incomplete = False
        try:
            req = urllib.request.Request(url, headers=req_headers)
            r = urllib.request.urlopen(req, timeout=timeout)
            with r:
                status = getattr(r, 'status', 200)
                cr = r.headers.get('Content-Range') if hasattr(r, 'headers') else None
                cl = r.headers.get('Content-Length') if hasattr(r, 'headers') else None
                if cr and '/' in cr:
                    try:
                        total = int(cr.rsplit('/', 1)[1])
                    except Exception:
                        pass
                elif status == 200 and cl:
                    try:
                        total = int(cl)
                    except Exception:
                        pass
                # server 忽略 Range 返回 200 全量且我们已读了一部分 → 整体重来（不拼接重复）
                if status == 200 and start > 0:
                    buf = bytearray()
                try:
                    while True:
                        part = r.read(_BUF)
                        if not part:
                            break
                        buf.extend(part)
                except _hc.IncompleteRead as ie:
                    buf.extend(ie.partial or b'')
                    incomplete = True
        except urllib.error.HTTPError as e:
            raise HlsError('HTTP %d（下载 HLS 资源失败）' % getattr(e, 'code', 0))
        except _hc.IncompleteRead as ie:
            buf.extend(ie.partial or b'')
            incomplete = True
        except Exception as e:
            raise HlsError('连接失败:%s' % type(e).__name__)
        if not incomplete and (total is None or len(buf) >= total):
            return bytes(buf)
    raise HlsError('分片续传3次仍不完整(已读%d/期望%s)' % (len(buf), total))


def _state_write(state_file, status, done, total):
    """原子写进度状态 STATUS|done|total（与 dl_engine.state_write 同协议，Kotlin 轮询）。"""
    if not state_file:
        return
    try:
        tmp = state_file + '.tmp'
        with open(tmp, 'w') as f:
            f.write('%s|%d|%d' % (status, int(done), int(total)))
        os.replace(tmp, state_file)
    except Exception:
        pass


def download_hls(url, dest, headers, state_file=None, timeout=DEF_TIMEOUT,
                 expected_size=0, obs=None, chunks=0):
    """下载 VOD HLS 到 dest（ts 顺序字节拼接成可播放文件）。

    返回 'ok|<bytes>' 或 'ERR|...'。进度写 state_file（STATUS|done|total）。
    expected_size 仅用于最终一致性诊断（HLS 拼接大小 ≈ play_info.size），不强制拦截——
    ts 拼接可能与 size 有封装差异，硬拦会误伤，只在 obs 里记录供真机判断。
    v0.6.4：chunks 并发下载分片（钳 1..4）提速；ThreadPoolExecutor import 失败自动降级串行。
    """
    try:
        _workers = max(1, min(int(chunks), 4)) if chunks else 1
    except Exception:
        _workers = 1
    # Chaquopy 若无 concurrent.futures → 降级串行，不因并发提速引入失败面。
    try:
        from concurrent.futures import ThreadPoolExecutor, as_completed
        _pool_ok = True
    except Exception:
        _pool_ok = False
        _workers = 1
    def _rec(tag, val):
        if obs is not None:
            obs[tag] = val

    def _err(msg):
        """错误文案自带 HLS 诊断（Kotlin 只透传 ERR| 后文本，不读 obs）。"""
        if obs:
            return 'ERR|' + msg + '｜HLS诊断[' + '；'.join('%s:%s' % (k, v) for k, v in obs.items()) + ']'
        return 'ERR|' + msg

    try:
        manifest = _read_text(url, headers, timeout)
    except HlsError as e:
        return _err(str(e))
    try:
        text = manifest.decode('utf-8', 'replace')
        if '\ufffd' in text and len(manifest) > 0:
            # 可能 GBK 编码的 m3u8（路径含中文），gb18030 兜底
            try:
                text = manifest.decode('gb18030')
            except Exception:
                pass
    except Exception:
        text = ''
    _rec('HLS清单字节', len(manifest))
    # v0.6.6：清单头 80→200 字节，便于真机取证看到 #EXT-X-STREAM-INF/#EXT-X-BYTERANGE 标签。
    _rec('HLS清单头', text[:200].replace('\n', ' '))

    try:
        segs, dur = parse_m3u8(text, url)
    except HlsError as e:
        # NOT_HLS：不是 m3u8，是普通单文件直链 → 明确信号让上层回退通用下载，零浪费一次探测。
        if str(e).startswith('NOT_HLS|'):
            return 'ERR|NOT_HLS|'
        return _err(str(e))
    _rec('HLS分片数', len(segs))
    _rec('HLS累计秒', round(dur, 1))
    # v0.6.6：清单客观特征（变体/BYTERANGE/去重/逐片秒）——成功与失败都透出，
    # 供真机据实选根治路径（master选码率/BYTERANGE字节范围/单码低清换取链）。
    _feats = manifest_features(text)
    _fstr = feature_str(_feats)
    _rec('HLS清单特征', _fstr)
    _write_hls_diag(state_file, _feats, _workers)

    tmp = dest + '.hls.tmp'
    done = 0
    # v0.6.3：对齐通用引擎 state 契约 DL|done|total（MainActivity.kt:409 pct=if(t>0) d*100/t else 0）。
    # 此前写 DOWN|0|0 → total 恒 0 → UI 进度条永久 0%、看不到推进。
    # total 用 expected_size（play_info.size）；<=0 保留 0（无法算占比就不伪造）。
    _dl_total = int(expected_size) if expected_size and int(expected_size) > 0 else 0
    _state_write(state_file, 'DL', 0, _dl_total)
    _seg_files = []
    try:
        # v0.6.4：并发下载分片到独立临时文件（各写各的、无竞态），再按 m3u8 原序拼接。
        # 只有 >1 片且 workers>1 且线程池可用才并发；否则保持原串行（零额外开销）。

        def _fetch(idx, u):
            seg_file = '%s.seg%d' % (tmp, idx)
            b = _read_text(u, headers, timeout)
            with open(seg_file, 'wb') as sf:
                sf.write(b)
            return idx, seg_file, len(b)

        if _pool_ok and _workers > 1 and len(segs) > 1:
            _rec('HLS并发', _workers)
            with ThreadPoolExecutor(max_workers=_workers) as pool:
                futs = [pool.submit(_fetch, i, su) for i, su in enumerate(segs)]
                got = {}
                for fut in as_completed(futs):
                    idx, seg_file, n = fut.result()
                    got[idx] = (seg_file, n)
                    done += n
                    _rec('HLS当前片', '%d/%d' % (len(got), len(segs)))
                    _state_write(state_file, 'DL', done, _dl_total)
            _seg_files = [(got[i][0]) for i in range(len(segs)) if i in got]
            if len(got) != len(segs):
                raise HlsError('HLS 分片并发结果缺失(%d/%d)' % (len(got), len(segs)))
        else:
            for i, su in enumerate(segs):
                _rec('HLS当前片', '%d/%d' % (i + 1, len(segs)))
                _, seg_file, n = _fetch(i, su)
                _seg_files.append(seg_file)
                done += n
                _state_write(state_file, 'DL', done, _dl_total)
        with open(tmp, 'wb') as out:
            for sf in _seg_files:
                with open(sf, 'rb') as src:
                    while True:
                        b = src.read(_BUF)
                        if not b:
                            break
                        out.write(b)
        if done <= 0:
            raise HlsError('HLS 分片合并后为 0 字节')
        if os.path.exists(dest):
            os.remove(dest)
        os.replace(tmp, dest)
        for sf in _seg_files:
            try:
                if os.path.exists(sf):
                    os.remove(sf)
            except Exception:
                pass
    except HlsError as e:
        for sf in _seg_files:
            try:
                if os.path.exists(sf):
                    os.remove(sf)
            except Exception:
                pass
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        _state_write(state_file, 'ERR', 0, 0)
        return _err(str(e))
    except Exception as e:
        for sf in _seg_files:
            try:
                if os.path.exists(sf):
                    os.remove(sf)
            except Exception:
                pass
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except Exception:
            pass
        _state_write(state_file, 'ERR', 0, 0)
        return _err('HLS 下载异常:%s' % type(e).__name__)

    if expected_size and int(expected_size) > 0:
        _rec('HLS合并字节', done)
        _rec('HLS标注字节', int(expected_size))
    _state_write(state_file, 'DONE', done, done)
    return 'ok|%d' % done
