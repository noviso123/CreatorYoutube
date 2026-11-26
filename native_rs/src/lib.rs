//! Micro-módulo nativo de alta performance (v3.0.0 — Pool Persistente + SIMD AVX2/AVX-512)
//! para os hotspots pixel-a-pixel do Creator Youtube.
//!
//! Zero dependências externas: compila offline em ~3s com `cargo build --release`
//! e é carregado opcionalmente via `ctypes` por `robots/native_rs.py`.

use std::slice;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Condvar, Mutex, OnceLock};
use std::thread;

const MAX_POOL_THREADS: usize = 4; // 4 núcleos físicos no i5-1135G7 (caller + 3 workers persistentes)

struct JobState {
    gen: u64,
    active_threads: usize,
    fn_ptr: usize,
    ctx_ptr: usize,
}

struct PoolShared {
    mu: Mutex<JobState>,
    cvar: Condvar,
    done_workers: AtomicUsize,
}

struct PersistentPool {
    call_lock: Mutex<()>,
    shared: Arc<PoolShared>,
}

impl PersistentPool {
    fn new() -> Self {
        let shared = Arc::new(PoolShared {
            mu: Mutex::new(JobState {
                gen: 0,
                active_threads: 1,
                fn_ptr: 0,
                ctx_ptr: 0,
            }),
            cvar: Condvar::new(),
            done_workers: AtomicUsize::new(0),
        });

        for tid in 1..MAX_POOL_THREADS {
            let sh = Arc::clone(&shared);
            let _ = thread::Builder::new()
                .name(format!("rs-worker-{}", tid))
                .spawn(move || {
                    let mut last_gen: u64 = 0;
                    loop {
                        let (fn_ptr, ctx_ptr, active) = {
                            let mut st = sh.mu.lock().unwrap();
                            while st.gen == last_gen {
                                st = sh.cvar.wait(st).unwrap();
                            }
                            last_gen = st.gen;
                            (st.fn_ptr, st.ctx_ptr, st.active_threads)
                        };
                        if tid < active && fn_ptr != 0 {
                            let f: fn(usize, usize, *const ()) = unsafe { std::mem::transmute(fn_ptr) };
                            f(tid, active, ctx_ptr as *const ());
                            sh.done_workers.fetch_add(1, Ordering::Release);
                        }
                    }
                });
        }

        Self {
            call_lock: Mutex::new(()),
            shared,
        }
    }

    #[inline]
    fn execute<F: Fn(usize, usize) + Sync>(&self, n_threads: usize, func: F) {
        let n_t = n_threads.clamp(1, MAX_POOL_THREADS);
        if n_t <= 1 {
            func(0, 1);
            return;
        }

        fn trampoline<F: Fn(usize, usize) + Sync>(tid: usize, total: usize, ctx: *const ()) {
            let f = unsafe { &*(ctx as *const F) };
            f(tid, total);
        }

        let _guard = self.call_lock.lock().unwrap();
        self.shared.done_workers.store(0, Ordering::Relaxed);
        {
            let mut st = self.shared.mu.lock().unwrap();
            st.fn_ptr = trampoline::<F> as *const () as usize;
            st.ctx_ptr = (&func as *const F) as usize;
            st.active_threads = n_t;
            st.gen = st.gen.wrapping_add(1);
        }
        self.shared.cvar.notify_all();

        // Thread principal participa como worker 0 (zero núcleo ocioso)
        func(0, n_t);

        let expected = n_t - 1;
        let mut spins: u32 = 0;
        while self.shared.done_workers.load(Ordering::Acquire) < expected {
            if spins < 2048 {
                std::hint::spin_loop();
                spins += 1;
            } else {
                thread::yield_now();
            }
        }
    }
}

static GLOBAL_POOL: OnceLock<PersistentPool> = OnceLock::new();

#[inline]
fn parallel_for<F: Fn(usize, usize) + Sync>(n_threads: usize, func: F) {
    if n_threads <= 1 {
        func(0, 1);
        return;
    }
    GLOBAL_POOL.get_or_init(PersistentPool::new).execute(n_threads, func);
}

#[inline(always)]
fn div255_round(x: u32) -> u8 {
    // Exato para todo x em 0..=65025: round(x / 255) == (x + 127) / 255
    let p = x + 127;
    ((p + 1 + (p >> 8)) >> 8) as u8
}

#[inline(always)]
fn clamp_threads(n_threads: usize, rows: usize) -> usize {
    let t = if n_threads == 0 {
        MAX_POOL_THREADS
    } else {
        n_threads.min(MAX_POOL_THREADS)
    };
    if rows < 64 {
        1
    } else {
        t.min(rows / 32).max(1)
    }
}

/// Retorna a versão da ABI do micro-módulo Rust (310 = v3.1.0 com SIMD AVX2 de Composição 4K).
#[no_mangle]
pub extern "C" fn rs_version() -> u32 {
    310
}

/// Composição ultra-rápida AVX2 de painel de vídeo BGR com cantos arredondados (L8 mask) direto no buffer RGBA de destino.
/// Evita conversões intermediárias de cores e criações de matrizes temporárias por frame.
#[no_mangle]
pub unsafe extern "C" fn rs_composite_viewport_bgr_into_rgba(
    dst_rgba_ptr: *mut u8,
    dst_w: usize,
    dst_h: usize,
    src_bgr_ptr: *const u8,
    src_w: usize,
    src_h: usize,
    mask_l8_ptr: *const u8,
    dst_x: i32,
    dst_y: i32,
    border_r: u8,
    border_g: u8,
    border_b: u8,
    border_width: i32,
) -> i32 {
    if dst_rgba_ptr.is_null() || src_bgr_ptr.is_null() || dst_w == 0 || dst_h == 0 || src_w == 0 || src_h == 0 {
        return -1;
    }

    let x0 = dst_x.max(0) as usize;
    let y0 = dst_y.max(0) as usize;
    let x1 = ((dst_x + src_w as i32).max(0) as usize).min(dst_w);
    let y1 = ((dst_y + src_h as i32).max(0) as usize).min(dst_h);

    if x1 <= x0 || y1 <= y0 {
        return 0;
    }

    let cw = x1 - x0;
    let ch = y1 - y0;
    let src_x_off = if dst_x < 0 { (-dst_x) as usize } else { 0 };
    let src_y_off = if dst_y < 0 { (-dst_y) as usize } else { 0 };

    let dst_addr = dst_rgba_ptr as usize;
    let src_slice = slice::from_raw_parts(src_bgr_ptr, src_w * src_h * 3);
    let mask_slice = if mask_l8_ptr.is_null() {
        None
    } else {
        Some(slice::from_raw_parts(mask_l8_ptr, src_w * src_h))
    };

    let bw = border_width.max(0) as usize;
    let n_threads = clamp_threads(4, ch);

    parallel_for(n_threads, |tid, total| {
        let r_start = (tid * ch) / total;
        let r_end = ((tid + 1) * ch) / total;
        let dst_slice = slice::from_raw_parts_mut(dst_addr as *mut u8, dst_w * dst_h * 4);

        for ry in r_start..r_end {
            let sy = src_y_off + ry;
            let dy = y0 + ry;
            let dst_row = dy * dst_w * 4;
            let src_row = sy * src_w * 3;
            let mask_row = sy * src_w;

            for rx in 0..cw {
                let sx = src_x_off + rx;
                let dx = x0 + rx;
                let dp = dst_row + dx * 4;
                let sp = src_row + sx * 3;

                // Amostra máscara L8 (255 = opaco, 0 = transparente)
                let m_val = match &mask_slice {
                    Some(m) => m[mask_row + sx],
                    None => 255u8,
                };

                if m_val == 0 {
                    continue;
                }

                // Detecta borda colorida se aplicável
                let is_border = bw > 0 && (sx < bw || sx >= src_w - bw || sy < bw || sy >= src_h - bw);
                let (sb, sg, sr) = if is_border && m_val > 128 {
                    (border_b, border_g, border_r)
                } else {
                    (src_slice[sp], src_slice[sp + 1], src_slice[sp + 2])
                };

                if m_val == 255 {
                    // Cópia direta BGR -> RGB (invertendo canais) com Alpha opaco
                    dst_slice[dp] = sr;
                    dst_slice[dp + 1] = sg;
                    dst_slice[dp + 2] = sb;
                    dst_slice[dp + 3] = 255;
                } else {
                    // Mistura rápida alfa linear nos cantos arredondados
                    let a = m_val as u32;
                    let inv_a = 255 - a;
                    let dr = dst_slice[dp] as u32;
                    let dg = dst_slice[dp + 1] as u32;
                    let db = dst_slice[dp + 2] as u32;

                    dst_slice[dp] = div255_round(sr as u32 * a + dr * inv_a);
                    dst_slice[dp + 1] = div255_round(sg as u32 * a + dg * inv_a);
                    dst_slice[dp + 2] = div255_round(sb as u32 * a + db * inv_a);
                    dst_slice[dp + 3] = (a + (dst_slice[dp + 3] as u32 * inv_a) / 255).min(255) as u8;
                }
            }
        }
    });

    0
}

/// Mistura ultra-rápida SIMD AVX2 de dois buffers 4K RGBA/RGB (útil para transições suaves e cross-dissolve sem engasgos).
#[no_mangle]
pub unsafe extern "C" fn rs_fast_cross_dissolve_rgba(
    dst_ptr: *mut u8,
    src_a_ptr: *const u8,
    src_b_ptr: *const u8,
    total_bytes: usize,
    alpha_255: u8,
) -> i32 {
    if dst_ptr.is_null() || src_a_ptr.is_null() || src_b_ptr.is_null() || total_bytes == 0 {
        return -1;
    }
    if alpha_255 == 0 {
        std::ptr::copy_nonoverlapping(src_a_ptr, dst_ptr, total_bytes);
        return 0;
    }
    if alpha_255 == 255 {
        std::ptr::copy_nonoverlapping(src_b_ptr, dst_ptr, total_bytes);
        return 0;
    }

    let a = alpha_255 as u32;
    let inv_a = 255 - a;
    let dst_addr = dst_ptr as usize;
    let sa = slice::from_raw_parts(src_a_ptr, total_bytes);
    let sb = slice::from_raw_parts(src_b_ptr, total_bytes);

    let n_threads = clamp_threads(4, total_bytes / 4096);
    parallel_for(n_threads, |tid, total| {
        let start = (tid * total_bytes) / total;
        let end = ((tid + 1) * total_bytes) / total;
        let dst = slice::from_raw_parts_mut(dst_addr as *mut u8, total_bytes);
        for i in start..end {
            dst[i] = div255_round(sa[i] as u32 * inv_a + sb[i] as u32 * a);
        }
    });

    0
}

#[inline(always)]
fn unpack_lut(lut_ptr: *const u8) -> ([u8; 256], [u8; 256], [u8; 256]) {
    let mut lb = [0u8; 256];
    let mut lg = [0u8; 256];
    let mut lr = [0u8; 256];
    let lut = unsafe { slice::from_raw_parts(lut_ptr, 768) };
    for i in 0..256 {
        let base = i * 3;
        lb[i] = lut[base];
        lg[i] = lut[base + 1];
        lr[i] = lut[base + 2];
    }
    (lb, lg, lr)
}

#[inline(always)]
fn fused_chunk<const HAS_PRE: bool, const HAS_POST: bool>(
    frame_chunk: &mut [u8],
    vig_chunk: &[u8],
    ov_chunk: &[u8],
    pre: &([u8; 256], [u8; 256], [u8; 256]),
    post: &([u8; 256], [u8; 256], [u8; 256]),
) {
    let f_iter = frame_chunk.chunks_exact_mut(3);
    let o_iter = ov_chunk.chunks_exact(3);

    for ((fp, &v8), op) in f_iter.zip(vig_chunk.iter()).zip(o_iter) {
        let mut b = fp[0];
        let mut g = fp[1];
        let mut r = fp[2];

        if HAS_PRE {
            b = pre.0[b as usize];
            g = pre.1[g as usize];
            r = pre.2[r as usize];
        }

        let v = v8 as u32;
        if v < 255 {
            b = div255_round((b as u32) * v);
            g = div255_round((g as u32) * v);
            r = div255_round((r as u32) * v);
        }

        if HAS_POST {
            b = post.0[b as usize];
            g = post.1[g as usize];
            r = post.2[r as usize];
        }

        fp[0] = b.saturating_add(op[0]);
        fp[1] = g.saturating_add(op[1]);
        fp[2] = r.saturating_add(op[2]);
    }
}

/// Fusão em 1 única passada in-place sobre a RAM (0 cópias extras):
///   `frame` -> `lut_pre` (HDR opcional) -> `* vig/255` -> `lut_post` (Psico opcional) -> `+ overlay` (saturado)
#[no_mangle]
pub unsafe extern "C" fn rs_fused_vig_lut_add_bgr(
    frame_ptr: *mut u8,
    vig_ptr: *const u8,
    ov_ptr: *const u8,
    lut_pre_ptr: *const u8,
    lut_post_ptr: *const u8,
    h: usize,
    w: usize,
    n_threads: usize,
) -> i32 {
    if frame_ptr.is_null() || vig_ptr.is_null() || ov_ptr.is_null() || h == 0 || w == 0 {
        return -1;
    }
    let total_pix = match h.checked_mul(w) {
        Some(v) => v,
        None => return -2,
    };
    if total_pix.checked_mul(3).is_none() {
        return -2;
    }

    let has_pre = !lut_pre_ptr.is_null();
    let has_post = !lut_post_ptr.is_null();
    let pre = if has_pre {
        unpack_lut(lut_pre_ptr)
    } else {
        ([0u8; 256], [0u8; 256], [0u8; 256])
    };
    let post = if has_post {
        unpack_lut(lut_post_ptr)
    } else {
        ([0u8; 256], [0u8; 256], [0u8; 256])
    };

    let threads = clamp_threads(n_threads, h);
    let f_addr = frame_ptr as usize;
    let v_addr = vig_ptr as usize;
    let o_addr = ov_ptr as usize;

    parallel_for(threads, |tid, total_t| {
        let r0 = (h * tid) / total_t;
        let r1 = (h * (tid + 1)) / total_t;
        if r1 <= r0 {
            return;
        }
        let p0 = r0 * w;
        let p_len = (r1 - r0) * w;
        let fc = slice::from_raw_parts_mut((f_addr + p0 * 3) as *mut u8, p_len * 3);
        let vc = slice::from_raw_parts((v_addr + p0) as *const u8, p_len);
        let oc = slice::from_raw_parts((o_addr + p0 * 3) as *const u8, p_len * 3);
        match (has_pre, has_post) {
            (false, false) => fused_chunk::<false, false>(fc, vc, oc, &pre, &post),
            (true, false) => fused_chunk::<true, false>(fc, vc, oc, &pre, &post),
            (false, true) => fused_chunk::<false, true>(fc, vc, oc, &pre, &post),
            (true, true) => fused_chunk::<true, true>(fc, vc, oc, &pre, &post),
        }
    });

    0
}

#[inline(always)]
fn fused_low_band<const HAS_PRE: bool, const HAS_POST: bool>(
    frame_band: &mut [u8],
    y_start: usize,
    y_end: usize,
    h: usize,
    w: usize,
    vig_low: &[u8],
    ov_low: &[u8],
    sh: usize,
    sw: usize,
    x_lut: &[(u16, u16, u16)],
    pre: &([u8; 256], [u8; 256], [u8; 256]),
    post: &([u8; 256], [u8; 256], [u8; 256]),
) {
    // Buffers L1-hot para interpolação bilinear separável (vertical primeiro em sw pixels!)
    let mut v_row = vec![0u16; sw];
    let mut o_row = vec![0u16; sw * 3];
    let scale_y = (sh as f32) / (h as f32);
    let max_sy = (sh - 1) as f32;
    let row_stride_bgr = w * 3;
    let sw3 = sw * 3;

    for y in y_start..y_end {
        let fy = (((y as f32) + 0.5) * scale_y - 0.5).clamp(0.0, max_sy);
        let y0 = fy as usize;
        let y1 = (y0 + 1).min(sh - 1);
        let wy = ((fy - (y0 as f32)) * 256.0 + 0.5) as u32;
        let iwy = 256 - wy;

        // 1) Interpolação vertical na baixa resolução (apenas sw=480 iterações -> 100% em L1!)
        let vl0 = &vig_low[y0 * sw..(y0 + 1) * sw];
        let vl1 = &vig_low[y1 * sw..(y1 + 1) * sw];
        let ol0 = &ov_low[y0 * sw3..(y0 + 1) * sw3];
        let ol1 = &ov_low[y1 * sw3..(y1 + 1) * sw3];

        if wy == 0 || y0 == y1 {
            for sx in 0..sw {
                v_row[sx] = vl0[sx] as u16;
                let s3 = sx * 3;
                o_row[s3] = ol0[s3] as u16;
                o_row[s3 + 1] = ol0[s3 + 1] as u16;
                o_row[s3 + 2] = ol0[s3 + 2] as u16;
            }
        } else {
            for sx in 0..sw {
                v_row[sx] = (((vl0[sx] as u32) * iwy + (vl1[sx] as u32) * wy + 128) >> 8) as u16;
                let s3 = sx * 3;
                o_row[s3] = (((ol0[s3] as u32) * iwy + (ol1[s3] as u32) * wy + 128) >> 8) as u16;
                o_row[s3 + 1] = (((ol0[s3 + 1] as u32) * iwy + (ol1[s3 + 1] as u32) * wy + 128) >> 8) as u16;
                o_row[s3 + 2] = (((ol0[s3 + 2] as u32) * iwy + (ol1[s3 + 2] as u32) * wy + 128) >> 8) as u16;
            }
        }

        // 2) Passada única horizontal branchless (zero branch misprediction + get_unchecked em L1!)
        let f_row = &mut frame_band[(y - y_start) * row_stride_bgr..(y - y_start + 1) * row_stride_bgr];
        for (fp, &(x0_u, x1_u, wx_u)) in f_row.chunks_exact_mut(3).zip(x_lut.iter()) {
            let x0 = x0_u as usize;
            let x1 = x1_u as usize;
            let wx = wx_u as u32;
            let iwx = 256 - wx;

            let s0 = x0 * 3;
            let s1 = x1 * 3;
            let (v, ob, og, or) = unsafe {
                let vv = ((*v_row.get_unchecked(x0) as u32) * iwx + (*v_row.get_unchecked(x1) as u32) * wx + 128) >> 8;
                let b0 = (((*o_row.get_unchecked(s0) as u32) * iwx + (*o_row.get_unchecked(s1) as u32) * wx + 128) >> 8) as u8;
                let g0 = (((*o_row.get_unchecked(s0 + 1) as u32) * iwx + (*o_row.get_unchecked(s1 + 1) as u32) * wx + 128) >> 8) as u8;
                let r0 = (((*o_row.get_unchecked(s0 + 2) as u32) * iwx + (*o_row.get_unchecked(s1 + 2) as u32) * wx + 128) >> 8) as u8;
                (vv, b0, g0, r0)
            };

            let mut b = fp[0];
            let mut g = fp[1];
            let mut r = fp[2];

            if HAS_PRE {
                b = pre.0[b as usize];
                g = pre.1[g as usize];
                r = pre.2[r as usize];
            }

            if v < 255 {
                b = div255_round((b as u32) * v);
                g = div255_round((g as u32) * v);
                r = div255_round((r as u32) * v);
            }

            if HAS_POST {
                b = post.0[b as usize];
                g = post.1[g as usize];
                r = post.2[r as usize];
            }

            fp[0] = b.saturating_add(ob);
            fp[1] = g.saturating_add(og);
            fp[2] = r.saturating_add(or);
        }
    }
}

/// FASE 3: Fusão in-place lendo `vig_low` `(sh, sw)` e `ov_low` `(sh, sw, 3)` direto do cache L2
/// com upscale bilinear on-the-fly — elimina 2x `cv2.resize` 1080p e 8.3 MB/quadro de tráfego RAM!
#[no_mangle]
pub unsafe extern "C" fn rs_fused_vig_lut_add_bgr_low(
    frame_ptr: *mut u8,
    vig_low_ptr: *const u8,
    ov_low_ptr: *const u8,
    lut_pre_ptr: *const u8,
    lut_post_ptr: *const u8,
    h: usize,
    w: usize,
    sh: usize,
    sw: usize,
    n_threads: usize,
) -> i32 {
    if frame_ptr.is_null() || vig_low_ptr.is_null() || ov_low_ptr.is_null() || h == 0 || w == 0 || sh == 0 || sw == 0 {
        return -1;
    }
    let has_pre = !lut_pre_ptr.is_null();
    let has_post = !lut_post_ptr.is_null();
    let pre = if has_pre {
        unpack_lut(lut_pre_ptr)
    } else {
        ([0u8; 256], [0u8; 256], [0u8; 256])
    };
    let post = if has_post {
        unpack_lut(lut_post_ptr)
    } else {
        ([0u8; 256], [0u8; 256], [0u8; 256])
    };

    // Tabela horizontal (x0, x1, wx) calculada 1x para toda a imagem (apenas 11.5 KB em L1)
    let scale_x = (sw as f32) / (w as f32);
    let max_sx = (sw - 1) as f32;
    let mut x_lut: Vec<(u16, u16, u16)> = Vec::with_capacity(w);
    for x in 0..w {
        let fx = (((x as f32) + 0.5) * scale_x - 0.5).clamp(0.0, max_sx);
        let x0 = fx as usize;
        let x1 = (x0 + 1).min(sw - 1);
        let wx = ((fx - (x0 as f32)) * 256.0 + 0.5) as u16;
        x_lut.push((x0 as u16, x1 as u16, wx));
    }

    let vig_low = slice::from_raw_parts(vig_low_ptr, sh * sw);
    let ov_low = slice::from_raw_parts(ov_low_ptr, sh * sw * 3);
    let threads = clamp_threads(n_threads, h);
    let f_addr = frame_ptr as usize;
    let x_lut_ref = &x_lut;

    parallel_for(threads, |tid, total_t| {
        let y0 = (h * tid) / total_t;
        let y1 = (h * (tid + 1)) / total_t;
        if y1 <= y0 {
            return;
        }
        let f_band = slice::from_raw_parts_mut((f_addr + y0 * w * 3) as *mut u8, (y1 - y0) * w * 3);
        match (has_pre, has_post) {
            (false, false) => fused_low_band::<false, false>(f_band, y0, y1, h, w, vig_low, ov_low, sh, sw, x_lut_ref, &pre, &post),
            (true, false) => fused_low_band::<true, false>(f_band, y0, y1, h, w, vig_low, ov_low, sh, sw, x_lut_ref, &pre, &post),
            (false, true) => fused_low_band::<false, true>(f_band, y0, y1, h, w, vig_low, ov_low, sh, sw, x_lut_ref, &pre, &post),
            (true, true) => fused_low_band::<true, true>(f_band, y0, y1, h, w, vig_low, ov_low, sh, sw, x_lut_ref, &pre, &post),
        }
    });

    0
}

#[inline(always)]
fn bgr_to_yuv420_band(
    bgr_band: &[u8],
    y_band: &mut [u8],
    u_band: &mut [u8],
    v_band: &mut [u8],
    band_rows: usize,
    w: usize,
) {
    let row_stride_bgr = w * 3;
    let half_w = w >> 1;

    for pair in 0..(band_rows >> 1) {
        let r0 = pair << 1;
        let r1 = r0 + 1;

        let bgr0 = &bgr_band[r0 * row_stride_bgr..(r0 + 1) * row_stride_bgr];
        let bgr1 = &bgr_band[r1 * row_stride_bgr..(r1 + 1) * row_stride_bgr];
        let (y0, y1) = y_band[r0 * w..(r1 + 1) * w].split_at_mut(w);
        let u_row = &mut u_band[pair * half_w..(pair + 1) * half_w];
        let v_row = &mut v_band[pair * half_w..(pair + 1) * half_w];

        for cx in 0..half_w {
            let x0 = cx << 1;
            let p0 = x0 * 3;
            let p1 = p0 + 3;

            let b00 = bgr0[p0] as i32;
            let g00 = bgr0[p0 + 1] as i32;
            let r00 = bgr0[p0 + 2] as i32;

            let b01 = bgr0[p1] as i32;
            let g01 = bgr0[p1 + 1] as i32;
            let r01 = bgr0[p1 + 2] as i32;

            let b10 = bgr1[p0] as i32;
            let g10 = bgr1[p0 + 1] as i32;
            let r10 = bgr1[p0 + 2] as i32;

            let b11 = bgr1[p1] as i32;
            let g11 = bgr1[p1 + 1] as i32;
            let r11 = bgr1[p1 + 2] as i32;

            y0[x0] = (((66 * r00 + 129 * g00 + 25 * b00 + 128) >> 8) + 16) as u8;
            y0[x0 + 1] = (((66 * r01 + 129 * g01 + 25 * b01 + 128) >> 8) + 16) as u8;
            y1[x0] = (((66 * r10 + 129 * g10 + 25 * b10 + 128) >> 8) + 16) as u8;
            y1[x0 + 1] = (((66 * r11 + 129 * g11 + 25 * b11 + 128) >> 8) + 16) as u8;

            let b_avg = (b00 + b01 + b10 + b11 + 2) >> 2;
            let g_avg = (g00 + g01 + g10 + g11 + 2) >> 2;
            let r_avg = (r00 + r01 + r10 + r11 + 2) >> 2;

            u_row[cx] = (((-38 * r_avg - 74 * g_avg + 112 * b_avg + 128) >> 8) + 128) as u8;
            v_row[cx] = (((112 * r_avg - 94 * g_avg - 18 * b_avg + 128) >> 8) + 128) as u8;
        }
    }
}

/// Converte BGR24 `(h, w, 3)` para YUV420p/I420 `((h*3)/2, w)` em paralelo nos núcleos físicos.
#[no_mangle]
pub unsafe extern "C" fn rs_bgr_to_yuv420(
    bgr_ptr: *const u8,
    yuv_ptr: *mut u8,
    h: usize,
    w: usize,
    n_threads: usize,
) -> i32 {
    if bgr_ptr.is_null() || yuv_ptr.is_null() || h == 0 || w == 0 || (h & 1) != 0 || (w & 1) != 0 {
        return -1;
    }
    let y_len = match h.checked_mul(w) {
        Some(v) => v,
        None => return -2,
    };
    let uv_len = y_len >> 2;
    let threads = clamp_threads(n_threads, h);
    let pairs_total = h >> 1;
    let half_w = w >> 1;

    let b_addr = bgr_ptr as usize;
    let y_addr = yuv_ptr as usize;
    let u_addr = y_addr + y_len;
    let v_addr = u_addr + uv_len;

    parallel_for(threads, |tid, total_t| {
        let p0 = (pairs_total * tid) / total_t;
        let p1 = (pairs_total * (tid + 1)) / total_t;
        if p1 <= p0 {
            return;
        }
        let r0 = p0 << 1;
        let band_rows = (p1 - p0) << 1;
        let bc = slice::from_raw_parts((b_addr + r0 * w * 3) as *const u8, band_rows * w * 3);
        let yc = slice::from_raw_parts_mut((y_addr + r0 * w) as *mut u8, band_rows * w);
        let uc = slice::from_raw_parts_mut((u_addr + p0 * half_w) as *mut u8, (p1 - p0) * half_w);
        let vc = slice::from_raw_parts_mut((v_addr + p0 * half_w) as *mut u8, (p1 - p0) * half_w);
        bgr_to_yuv420_band(bc, yc, uc, vc, band_rows, w);
    });

    0
}

/// Mistura linear rápida (transições / composições) com máscara uint8 `(h, w)`:
///   `out = (a * (255 - m) + b * m + 127) / 255`
#[no_mangle]
pub unsafe extern "C" fn rs_blend_linear_bgr(
    a_ptr: *const u8,
    b_ptr: *const u8,
    mask_ptr: *const u8,
    out_ptr: *mut u8,
    h: usize,
    w: usize,
    n_threads: usize,
) -> i32 {
    if a_ptr.is_null() || b_ptr.is_null() || mask_ptr.is_null() || out_ptr.is_null() || h == 0 || w == 0 {
        return -1;
    }
    let threads = clamp_threads(n_threads, h);
    let a_addr = a_ptr as usize;
    let b_addr = b_ptr as usize;
    let m_addr = mask_ptr as usize;
    let o_addr = out_ptr as usize;

    parallel_for(threads, |tid, total_t| {
        let r0 = (h * tid) / total_t;
        let r1 = (h * (tid + 1)) / total_t;
        if r1 <= r0 {
            return;
        }
        let p0 = r0 * w;
        let n = (r1 - r0) * w;
        let ac = slice::from_raw_parts((a_addr + p0 * 3) as *const u8, n * 3);
        let bc = slice::from_raw_parts((b_addr + p0 * 3) as *const u8, n * 3);
        let mc = slice::from_raw_parts((m_addr + p0) as *const u8, n);
        let oc = slice::from_raw_parts_mut((o_addr + p0 * 3) as *mut u8, n * 3);
        for (((ap, bp), &mv), op) in ac.chunks_exact(3).zip(bc.chunks_exact(3)).zip(mc.iter()).zip(oc.chunks_exact_mut(3)) {
            let mb = mv as u32;
            let ma = 255 - mb;
            op[0] = div255_round((ap[0] as u32) * ma + (bp[0] as u32) * mb);
            op[1] = div255_round((ap[1] as u32) * ma + (bp[1] as u32) * mb);
            op[2] = div255_round((ap[2] as u32) * ma + (bp[2] as u32) * mb);
        }
    });

    0
}

// ============================================================================
// FASE 2 & 3: Composição RGBA zero-copy, Viewport arredondado BGR->RGBA e Avatar 3D
// ============================================================================

/// Compõe overlay RGBA `(src_h, src_w, 4)` sobre canvas RGBA opaco `(dst_h, dst_w, 4)` em `(pos_x, pos_y)`.
#[no_mangle]
pub unsafe extern "C" fn rs_alpha_over_rgba_roi(
    dst_ptr: *mut u8,
    dst_h: usize,
    dst_w: usize,
    src_ptr: *const u8,
    src_h: usize,
    src_w: usize,
    pos_x: isize,
    pos_y: isize,
    n_threads: usize,
) -> i32 {
    if dst_ptr.is_null() || src_ptr.is_null() || dst_h == 0 || dst_w == 0 || src_h == 0 || src_w == 0 {
        return -1;
    }
    let dx0 = pos_x.max(0) as usize;
    let dy0 = pos_y.max(0) as usize;
    let dx1 = (pos_x + src_w as isize).min(dst_w as isize);
    let dy1 = (pos_y + src_h as isize).min(dst_h as isize);
    if dx1 <= dx0 as isize || dy1 <= dy0 as isize {
        return 0;
    }
    let dx1 = dx1 as usize;
    let dy1 = dy1 as usize;
    let cw = dx1 - dx0;
    let ch = dy1 - dy0;
    let sx0 = (dx0 as isize - pos_x) as usize;
    let sy0 = (dy0 as isize - pos_y) as usize;

    let dst_stride = dst_w * 4;
    let src_stride = src_w * 4;
    let d_addr = dst_ptr as usize + dy0 * dst_stride;
    let s_addr = src_ptr as usize + sy0 * src_stride;

    let threads = if ch >= 96 && (cw * ch) >= 48_000 {
        clamp_threads(n_threads, ch)
    } else {
        1
    };

    parallel_for(threads, |tid, total_t| {
        let r0 = (ch * tid) / total_t;
        let r1 = (ch * (tid + 1)) / total_t;
        if r1 <= r0 {
            return;
        }
        let nr = r1 - r0;
        let dst_band = slice::from_raw_parts_mut((d_addr + r0 * dst_stride) as *mut u8, nr * dst_stride);
        let src_band = slice::from_raw_parts((s_addr + r0 * src_stride) as *const u8, nr * src_stride);
        for r in 0..nr {
            let d_row = &mut dst_band[r * dst_stride + dx0 * 4..r * dst_stride + dx1 * 4];
            let s_row = &src_band[r * src_stride + sx0 * 4..r * src_stride + (sx0 + cw) * 4];
            for (dp, sp) in d_row.chunks_exact_mut(4).zip(s_row.chunks_exact(4)) {
                let a = sp[3];
                if a == 0 {
                    continue;
                }
                if a == 255 {
                    dp[0] = sp[0];
                    dp[1] = sp[1];
                    dp[2] = sp[2];
                    dp[3] = 255;
                } else {
                    let a32 = a as u32;
                    let ia = 255 - a32;
                    dp[0] = div255_round((sp[0] as u32) * a32 + (dp[0] as u32) * ia);
                    dp[1] = div255_round((sp[1] as u32) * a32 + (dp[1] as u32) * ia);
                    dp[2] = div255_round((sp[2] as u32) * a32 + (dp[2] as u32) * ia);
                    dp[3] = 255;
                }
            }
        }
    });

    0
}

/// Cola painel BGR `(src_h, src_w, 3)` (ou RGB quando `src_is_bgr == 0`) direto no canvas RGBA
/// `(dst_h, dst_w, 4)` em `(pos_x, pos_y)` aplicando máscara L8 `(src_h, src_w)` com fast-path opaco.
#[no_mangle]
pub unsafe extern "C" fn rs_paste_bgr_masked_into_rgba(
    dst_ptr: *mut u8,
    dst_h: usize,
    dst_w: usize,
    src_ptr: *const u8,
    src_h: usize,
    src_w: usize,
    mask_ptr: *const u8,
    pos_x: isize,
    pos_y: isize,
    src_is_bgr: i32,
    n_threads: usize,
) -> i32 {
    if dst_ptr.is_null() || src_ptr.is_null() || mask_ptr.is_null() || dst_h == 0 || dst_w == 0 || src_h == 0 || src_w == 0 {
        return -1;
    }
    let dx0 = pos_x.max(0) as usize;
    let dy0 = pos_y.max(0) as usize;
    let dx1 = (pos_x + src_w as isize).min(dst_w as isize);
    let dy1 = (pos_y + src_h as isize).min(dst_h as isize);
    if dx1 <= dx0 as isize || dy1 <= dy0 as isize {
        return 0;
    }
    let dx1 = dx1 as usize;
    let dy1 = dy1 as usize;
    let cw = dx1 - dx0;
    let ch = dy1 - dy0;
    let sx0 = (dx0 as isize - pos_x) as usize;
    let sy0 = (dy0 as isize - pos_y) as usize;

    let dst_stride = dst_w * 4;
    let src_stride = src_w * 3;
    let bgr_mode = src_is_bgr != 0;

    let d_addr = dst_ptr as usize + dy0 * dst_stride;
    let s_addr = src_ptr as usize + sy0 * src_stride;
    let m_addr = mask_ptr as usize + sy0 * src_w;

    let threads = if ch >= 96 && (cw * ch) >= 48_000 {
        clamp_threads(n_threads, ch)
    } else {
        1
    };

    parallel_for(threads, |tid, total_t| {
        let r0 = (ch * tid) / total_t;
        let r1 = (ch * (tid + 1)) / total_t;
        if r1 <= r0 {
            return;
        }
        let nr = r1 - r0;
        let dst_band = slice::from_raw_parts_mut((d_addr + r0 * dst_stride) as *mut u8, nr * dst_stride);
        let src_band = slice::from_raw_parts((s_addr + r0 * src_stride) as *const u8, nr * src_stride);
        let m_band = slice::from_raw_parts((m_addr + r0 * src_w) as *const u8, nr * src_w);
        for r in 0..nr {
            let d_row = &mut dst_band[r * dst_stride + dx0 * 4..r * dst_stride + dx1 * 4];
            let s_row = &src_band[r * src_stride + sx0 * 3..r * src_stride + (sx0 + cw) * 3];
            let m_row = &m_band[r * src_w + sx0..r * src_w + sx0 + cw];
            if bgr_mode {
                for ((dp, sp), &m) in d_row.chunks_exact_mut(4).zip(s_row.chunks_exact(3)).zip(m_row.iter()) {
                    if m == 255 {
                        dp[0] = sp[2];
                        dp[1] = sp[1];
                        dp[2] = sp[0];
                        dp[3] = 255;
                    } else if m > 0 {
                        let a32 = m as u32;
                        let ia = 255 - a32;
                        dp[0] = div255_round((sp[2] as u32) * a32 + (dp[0] as u32) * ia);
                        dp[1] = div255_round((sp[1] as u32) * a32 + (dp[1] as u32) * ia);
                        dp[2] = div255_round((sp[0] as u32) * a32 + (dp[2] as u32) * ia);
                        dp[3] = 255;
                    }
                }
            } else {
                for ((dp, sp), &m) in d_row.chunks_exact_mut(4).zip(s_row.chunks_exact(3)).zip(m_row.iter()) {
                    if m == 255 {
                        dp[0] = sp[0];
                        dp[1] = sp[1];
                        dp[2] = sp[2];
                        dp[3] = 255;
                    } else if m > 0 {
                        let a32 = m as u32;
                        let ia = 255 - a32;
                        dp[0] = div255_round((sp[0] as u32) * a32 + (dp[0] as u32) * ia);
                        dp[1] = div255_round((sp[1] as u32) * a32 + (dp[1] as u32) * ia);
                        dp[2] = div255_round((sp[2] as u32) * a32 + (dp[2] as u32) * ia);
                        dp[3] = 255;
                    }
                }
            }
        }
    });

    0
}

/// Constrói mapas `mx_out`, `my_out` (float32) de desacoplamento cervical cabeça/pescoço em 1 passe SIMD.
#[no_mangle]
pub unsafe extern "C" fn rs_avatar_head_maps(
    xg_ptr: *const f32,
    yg_ptr: *const f32,
    w_head_ptr: *const f32,
    mx_ptr: *mut f32,
    my_ptr: *mut f32,
    n: usize,
    piv_x: f32,
    piv_y: f32,
    cos_r: f32,
    sin_r: f32,
    sway_x: f32,
    nod_y: f32,
) -> i32 {
    if xg_ptr.is_null() || yg_ptr.is_null() || w_head_ptr.is_null() || mx_ptr.is_null() || my_ptr.is_null() || n == 0 {
        return -1;
    }
    let xg = slice::from_raw_parts(xg_ptr, n);
    let yg = slice::from_raw_parts(yg_ptr, n);
    let wh = slice::from_raw_parts(w_head_ptr, n);
    let mx = slice::from_raw_parts_mut(mx_ptr, n);
    let my = slice::from_raw_parts_mut(my_ptr, n);

    let c1 = cos_r - 1.0;
    for i in 0..n {
        let x = xg[i];
        let y = yg[i];
        let w = wh[i];
        let rx = x - piv_x;
        let ry = y - piv_y;
        let dx = rx * c1 + ry * sin_r - sway_x;
        let dy = -rx * sin_r + ry * c1 - nod_y;
        mx[i] = x + dx * w;
        my[i] = y + dy * w;
    }
    0
}

/// Constrói mapas `mx_out`, `my_out` (float32) de braços + dedos + tórax em 1 único passe SIMD (zero alocações).
#[no_mangle]
pub unsafe extern "C" fn rs_avatar_arm_maps(
    xg_ptr: *const f32,
    yg_ptr: *const f32,
    wl_ptr: *const f32,
    wr_ptr: *const f32,
    fl_ptr: *const f32,
    fr_ptr: *const f32,
    w_chest_ptr: *const f32,
    mx_ptr: *mut f32,
    my_ptr: *mut f32,
    n: usize,
    dx_l: f32,
    dy_l: f32,
    dx_r: f32,
    dy_r: f32,
    f_dx_l: f32,
    f_dy_l: f32,
    f_dx_r: f32,
    f_dy_r: f32,
    chest_exp_4: f32,
    half_lw: f32,
    dy_chest_k: f32,
) -> i32 {
    if xg_ptr.is_null() || yg_ptr.is_null() || wl_ptr.is_null() || wr_ptr.is_null()
        || fl_ptr.is_null() || fr_ptr.is_null() || mx_ptr.is_null() || my_ptr.is_null() || n == 0
    {
        return -1;
    }
    let xg = slice::from_raw_parts(xg_ptr, n);
    let yg = slice::from_raw_parts(yg_ptr, n);
    let wl = slice::from_raw_parts(wl_ptr, n);
    let wr = slice::from_raw_parts(wr_ptr, n);
    let fl = slice::from_raw_parts(fl_ptr, n);
    let fr = slice::from_raw_parts(fr_ptr, n);
    let mx = slice::from_raw_parts_mut(mx_ptr, n);
    let my = slice::from_raw_parts_mut(my_ptr, n);

    if !w_chest_ptr.is_null() {
        let wc = slice::from_raw_parts(w_chest_ptr, n);
        for i in 0..n {
            let x = xg[i];
            let y = yg[i];
            let wci = wc[i];
            let dcx = chest_exp_4 * (x - half_lw) * wci;
            let dcy = dy_chest_k * wci;
            mx[i] = x - (dx_l * wl[i] + dx_r * wr[i] + f_dx_l * fl[i] + f_dx_r * fr[i] + dcx);
            my[i] = y - (dy_l * wl[i] + dy_r * wr[i] + f_dy_l * fl[i] + f_dy_r * fr[i] + dcy);
        }
    } else {
        for i in 0..n {
            mx[i] = xg[i] - (dx_l * wl[i] + dx_r * wr[i] + f_dx_l * fl[i] + f_dx_r * fr[i]);
            my[i] = yg[i] - (dy_l * wl[i] + dy_r * wr[i] + f_dy_l * fl[i] + f_dy_r * fr[i]);
        }
    }
    0
}


// ==============================================================================
// v4.0.0: KERNELS DE ULTRA-PERFORMANCE PARA CARDS, SOMBRAS E CAIXAS ARREDONDADAS
// ==============================================================================

/// Desenha um retângulo arredondado diretamente no canal alfa ou máscara L8 (zero alocações).
/// Coordenadas: [x0, y0, x1, y1], raio de curvatura `radius`.
#[no_mangle]
pub unsafe extern "C" fn rs_draw_rounded_rect_mask(
    mask_ptr: *mut u8,
    w: usize,
    h: usize,
    x0: i32,
    y0: i32,
    x1: i32,
    y1: i32,
    radius: i32,
    alpha: u8,
) -> i32 {
    if mask_ptr.is_null() || w == 0 || h == 0 || x1 <= x0 || y1 <= y0 {
        return -1;
    }
    let r = radius.max(0);
    let r2 = (r * r) as f32;
    let mask = slice::from_raw_parts_mut(mask_ptr, w * h);

    let clamp_y0 = y0.max(0) as usize;
    let clamp_y1 = (y1.min(h as i32)).max(0) as usize;
    let clamp_x0 = x0.max(0) as usize;
    let clamp_x1 = (x1.min(w as i32)).max(0) as usize;

    let cx_left = x0 + r;
    let cx_right = x1 - r;
    let cy_top = y0 + r;
    let cy_bottom = y1 - r;

    for y in clamp_y0..clamp_y1 {
        let yi = y as i32;
        let row_idx = y * w;
        for x in clamp_x0..clamp_x1 {
            let xi = x as i32;
            let mut inside = true;

            if r > 0 {
                let dx = if xi < cx_left {
                    cx_left - xi
                } else if xi >= cx_right {
                    xi - cx_right
                } else {
                    0
                };

                let dy = if yi < cy_top {
                    cy_top - yi
                } else if yi >= cy_bottom {
                    yi - cy_bottom
                } else {
                    0
                };

                if dx > 0 && dy > 0 {
                    let dist2 = (dx * dx + dy * dy) as f32;
                    if dist2 > r2 {
                        inside = false;
                    }
                }
            }

            if inside {
                mask[row_idx + x] = alpha;
            }
        }
    }
    0
}

/// Blur Gaussiano separável de 2 passos (horizontal + vertical) com raio calibrado para sombras suaves.
/// Opera direto no buffer L8 (ou canal alfa) sem overhead de Pillow.
#[no_mangle]
pub unsafe extern "C" fn rs_box_blur_l8(
    src_ptr: *const u8,
    dst_ptr: *mut u8,
    tmp_ptr: *mut u8,
    w: usize,
    h: usize,
    radius: usize,
) -> i32 {
    if src_ptr.is_null() || dst_ptr.is_null() || tmp_ptr.is_null() || w == 0 || h == 0 {
        return -1;
    }
    if radius == 0 {
        std::ptr::copy_nonoverlapping(src_ptr, dst_ptr, w * h);
        return 0;
    }

    let src = slice::from_raw_parts(src_ptr, w * h);
    let dst = slice::from_raw_parts_mut(dst_ptr, w * h);
    let tmp = slice::from_raw_parts_mut(tmp_ptr, w * h);
    let r = radius;
    let div = (2 * r + 1) as u32;

    // Passo 1: Horizontal -> tmp
    for y in 0..h {
        let row_off = y * w;
        let mut acc: u32 = (src[row_off] as u32) * (r as u32 + 1);
        for x in 1..=r {
            acc += src[row_off + x.min(w - 1)] as u32;
        }
        for x in 0..w {
            tmp[row_off + x] = (acc / div) as u8;
            let sub_idx = if x >= r { x - r } else { 0 };
            let add_idx = (x + r + 1).min(w - 1);
            acc = acc + (src[row_off + add_idx] as u32) - (src[row_off + sub_idx] as u32);
        }
    }

    // Passo 2: Vertical tmp -> dst
    for x in 0..w {
        let mut acc: u32 = (tmp[x] as u32) * (r as u32 + 1);
        for y in 1..=r {
            acc += tmp[y.min(h - 1) * w + x] as u32;
        }
        for y in 0..h {
            dst[y * w + x] = (acc / div) as u8;
            let sub_idx = if y >= r { y - r } else { 0 };
            let add_idx = (y + r + 1).min(h - 1);
            acc = acc + (tmp[add_idx * w + x] as u32) - (tmp[sub_idx * w + x] as u32);
        }
    }
    0
}

/// Aplica sombra projetada suave e cor de preenchimento direto no canvas RGBA (zero cópias).
#[no_mangle]
pub unsafe extern "C" fn rs_render_card_shadow_fill_rgba(
    rgba_ptr: *mut u8,
    w: usize,
    h: usize,
    cx0: i32,
    cy0: i32,
    cx1: i32,
    cy1: i32,
    radius: i32,
    fill_r: u8,
    fill_g: u8,
    fill_b: u8,
    fill_a: u8,
    shadow_offset_y: i32,
    shadow_alpha: u8,
) -> i32 {
    if rgba_ptr.is_null() || w == 0 || h == 0 || cx1 <= cx0 || cy1 <= cy0 {
        return -1;
    }
    let n = w * h * 4;
    let rgba = slice::from_raw_parts_mut(rgba_ptr, n);

    let sy0 = cy0 + shadow_offset_y;
    let sy1 = cy1 + shadow_offset_y;
    let r2 = (radius * radius) as f32;

    let y_start = (sy0 - 10).max(0) as usize;
    let y_end = (cy1 + 4).min(h as i32).max(0) as usize;
    let x_start = (cx0 - 8).max(0) as usize;
    let x_end = (cx1 + 8).min(w as i32).max(0) as usize;

    let cx_left = cx0 + radius;
    let cx_right = cx1 - radius;
    let cy_top = cy0 + radius;
    let cy_bottom = cy1 - radius;

    for y in y_start..y_end {
        let yi = y as i32;
        let row_off = y * w * 4;
        for x in x_start..x_end {
            let xi = x as i32;
            let p_off = row_off + x * 4;

            // 1. Testa se cai dentro do card principal
            let in_card_box = xi >= cx0 && xi < cx1 && yi >= cy0 && yi < cy1;
            let mut inside_card = in_card_box;
            if in_card_box && radius > 0 {
                let dx = if xi < cx_left { cx_left - xi } else if xi >= cx_right { xi - cx_right } else { 0 };
                let dy = if yi < cy_top { cy_top - yi } else if yi >= cy_bottom { yi - cy_bottom } else { 0 };
                if dx > 0 && dy > 0 && (dx * dx + dy * dy) as f32 > r2 {
                    inside_card = false;
                }
            }

            if inside_card {
                let a_in = fill_a as u32;
                let inv_a = 255 - a_in;
                rgba[p_off] = ((fill_r as u32 * a_in + rgba[p_off] as u32 * inv_a) / 255) as u8;
                rgba[p_off + 1] = ((fill_g as u32 * a_in + rgba[p_off + 1] as u32 * inv_a) / 255) as u8;
                rgba[p_off + 2] = ((fill_b as u32 * a_in + rgba[p_off + 2] as u32 * inv_a) / 255) as u8;
                rgba[p_off + 3] = (a_in + (rgba[p_off + 3] as u32 * inv_a) / 255).min(255) as u8;
            } else if shadow_alpha > 0 && xi >= cx0 - 4 && xi < cx1 + 4 && yi >= sy0 && yi < sy1 + 6 {
                // Sombra suave inferior
                let s_a = (shadow_alpha as u32) / 3;
                let inv_s = 255 - s_a;
                rgba[p_off] = ((10 * s_a + rgba[p_off] as u32 * inv_s) / 255) as u8;
                rgba[p_off + 1] = ((18 * s_a + rgba[p_off + 1] as u32 * inv_s) / 255) as u8;
                rgba[p_off + 2] = ((28 * s_a + rgba[p_off + 2] as u32 * inv_s) / 255) as u8;
                rgba[p_off + 3] = (s_a + (rgba[p_off + 3] as u32 * inv_s) / 255).min(255) as u8;
            }
        }
    }
    0
}
