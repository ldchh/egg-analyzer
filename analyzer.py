import cv2
import numpy as np
import time
import os
import re

_OCR_ENGINE = None

def _get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        from rapidocr_onnxruntime import RapidOCR
        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE

def _box_center_y(box):
    try:
        ys = [pt[1] for pt in box]
        return float(sum(ys)) / max(len(ys), 1)
    except Exception:
        return 0.0

def _box_min_x(box):
    try:
        xs = [pt[0] for pt in box]
        return float(min(xs))
    except Exception:
        return 0.0

def _normalize_num_str(s):
    s = s.strip()
    s = s.replace("，", ".").replace(",", ".")
    s = re.sub(r"[^0-9.]", "", s)
    if not s:
        return ""
    if "." in s:
        return s
    digits = re.sub(r"[^0-9]", "", s)
    if len(digits) >= 3:
        return digits[:-2] + "." + digits[-2:]
    return digits

def _parse_ratio_text(text):
    if not text:
        return None
    t = text.replace("／", "/")
    t = t.replace(" ", "")
    m = re.search(r"([0-9][0-9\.,]*)/([0-9][0-9\.,]*)", t)
    if not m:
        return None
    left = _normalize_num_str(m.group(1))
    right = _normalize_num_str(m.group(2))
    if not left or not right:
        return None
    try:
        cur = float(left)
        maxv = float(right)
    except Exception:
        return None
    if maxv <= 0:
        return None
    if cur < 0:
        return None
    if cur > maxv * 2.0:
        return None
    return cur, maxv

def _extract_ocr_lines(ret):
    if ret is None:
        return []
    if isinstance(ret, tuple) and len(ret) >= 1:
        return ret[0] or []
    return ret or []

def _coerce_box_int(box):
    arr = np.array(box, dtype=np.float32).reshape(-1, 2)
    return arr

def _longest_true_run(mask_1d):
    if mask_1d is None:
        return None
    m = np.asarray(mask_1d, dtype=np.uint8).reshape(-1)
    if m.size == 0 or m.max() == 0:
        return None
    padded = np.pad(m.astype(np.int16), (1, 1), constant_values=0)
    diff = np.diff(padded)
    starts = np.where(diff == 1)[0]
    ends = np.where(diff == -1)[0]
    if starts.size == 0 or ends.size == 0:
        return None
    n = min(starts.size, ends.size)
    starts = starts[:n]
    ends = ends[:n]
    lengths = ends - starts
    if lengths.size == 0:
        return None
    i = int(np.argmax(lengths))
    return int(starts[i]), int(ends[i])

def _smooth_binary_1d(mask_1d, close_w=11, open_w=5):
    m = np.asarray(mask_1d, dtype=np.uint8).reshape(1, -1)
    if close_w and close_w > 1:
        m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((1, int(close_w)), np.uint8))
    if open_w and open_w > 1:
        m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((1, int(open_w)), np.uint8))
    return m.reshape(-1).astype(bool)

def analyze_image(image_bytes):
    """
    Analyzes the image to find the 5 qualification bars and calculate their grid counts.
    """
    try:
        # Decode image
        nparr = np.frombuffer(image_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        
        if img is None:
            raise ValueError("Could not decode image")

        # Resize for consistency (width 1280px)
        target_width = 1280
        h, w = img.shape[:2]
        scale = target_width / w
        img = cv2.resize(img, (target_width, int(h * scale)))
        
        timestamp = int(time.time())
        debug_filename = f"static/debug_{timestamp}.jpg"
        debug_mask_filename = f"static/debug_mask_{timestamp}.jpg"
        debug_img = img.copy()
        debug_ocr_filename = f"static/debug_ocr_{timestamp}.jpg"
        debug_bar_filename = f"static/debug_bar_{timestamp}.jpg"

        # ---------------------------------------------------------
        # Step 1: Detect Modal (Smart Crop)
        # ---------------------------------------------------------
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        _, mask_modal = cv2.threshold(gray, 200, 255, cv2.THRESH_BINARY)
        
        contours, _ = cv2.findContours(mask_modal, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if contours:
            modal_cnt = max(contours, key=cv2.contourArea)
            x_modal, y_modal, w_modal, h_modal = cv2.boundingRect(modal_cnt)
            if w_modal * h_modal > (target_width * int(h * scale)) * 0.3:
                crop_img = img[y_modal:y_modal+h_modal, x_modal:x_modal+w_modal]
                debug_img = crop_img.copy()
            else:
                crop_img = img
        else:
            crop_img = img

        h_crop, w_crop = crop_img.shape[:2]
        hsv = cv2.cvtColor(crop_img, cv2.COLOR_BGR2HSV)

        ocr_rows = []
        try:
            ocr = _get_ocr_engine()

            x0 = int(w_crop * 0.38)
            right_roi = crop_img[:, x0:]
            scale_up = 2.0
            right_large = cv2.resize(right_roi, None, fx=scale_up, fy=scale_up, interpolation=cv2.INTER_CUBIC)
            gray_roi = cv2.cvtColor(right_large, cv2.COLOR_BGR2GRAY)
            gray_roi = cv2.GaussianBlur(gray_roi, (3, 3), 0)
            _, bin_roi = cv2.threshold(gray_roi, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            bin_bgr = cv2.cvtColor(bin_roi, cv2.COLOR_GRAY2BGR)

            ocr_lines = []
            ocr_lines.extend(_extract_ocr_lines(ocr(right_large)))
            ocr_lines.extend(_extract_ocr_lines(ocr(bin_bgr)))

            candidates_ocr = []
            for line in ocr_lines:
                if not line or len(line) < 2:
                    continue
                box = _coerce_box_int(line[0])
                text_part = line[1]
                if isinstance(text_part, (list, tuple)) and len(text_part) >= 1:
                    text = str(text_part[0])
                    score = float(text_part[1]) if len(text_part) >= 2 else 1.0
                else:
                    text = str(text_part)
                    score = 1.0

                if "/" not in text and "／" not in text:
                    continue
                if not _parse_ratio_text(text):
                    continue

                box[:, 0] = (box[:, 0] / scale_up) + x0
                box[:, 1] = (box[:, 1] / scale_up)

                y_center = float(np.mean(box[:, 1]))
                x_min = float(np.min(box[:, 0]))
                x_max = float(np.max(box[:, 0]))

                if x_min < w_crop * 0.45:
                    continue
                if y_center < h_crop * 0.18 or y_center > h_crop * 0.94:
                    continue

                candidates_ocr.append({
                    "box": box,
                    "text": text,
                    "score": score,
                    "y": y_center,
                    "x_min": x_min,
                    "x_max": x_max,
                })

            candidates_ocr.sort(key=lambda d: (d["y"], -d["score"]))
            clusters = []
            for cand in candidates_ocr:
                placed = False
                for cluster in clusters:
                    if abs(cand["y"] - cluster["y"]) < 32:
                        if cand["score"] > cluster["best"]["score"]:
                            cluster["best"] = cand
                            cluster["y"] = (cluster["y"] + cand["y"]) / 2.0
                        placed = True
                        break
                if not placed:
                    clusters.append({"y": cand["y"], "best": cand})

            clusters.sort(key=lambda c: c["y"])
            best5 = [c["best"] for c in clusters][:5]
            if len(best5) == 5:
                ocr_rows = best5
                debug_ocr = crop_img.copy()
                for b in best5:
                    box_i = np.array(b["box"], dtype=np.int32)
                    cv2.polylines(debug_ocr, [box_i], True, (0, 255, 0), 2)
                    x_txt = int(np.min(box_i[:, 0]))
                    y_txt = int(np.min(box_i[:, 1])) - 6
                    cv2.putText(debug_ocr, "row", (x_txt, max(10, y_txt)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 0, 0), 2)
                cv2.imwrite(debug_ocr_filename, debug_ocr)
        except Exception:
            ocr_rows = []

        bar_details = []
        stats = []
        debug_bar = crop_img.copy()

        if len(ocr_rows) == 5:
            row_h = max(12, min(26, int(h_crop * 0.022)))
            x_left = int(w_crop * 0.10)
            for idx, r in enumerate(ocr_rows):
                ratio_pair = _parse_ratio_text(str(r.get("text", "")))
                is_full_by_text = False
                ratio_cur = None
                ratio_max = None
                if ratio_pair:
                    ratio_cur, ratio_max = ratio_pair
                    tol = max(0.02, float(ratio_max) * 0.002)
                    is_full_by_text = bool(abs(float(ratio_cur) - float(ratio_max)) <= tol)

                y_center = float(r["y"])
                x_right = int(r["x_min"]) - 12
                y0 = int(max(0, y_center - row_h))
                y1 = int(min(h_crop, y_center + row_h))
                x0 = int(max(0, x_left))
                x1 = int(min(w_crop, x_right))
                if x1 - x0 < 60 or y1 - y0 < 10:
                    bar_details.append({"row": idx, "error": "roi_too_small"})
                    continue

                roi = crop_img[y0:y1, x0:x1]
                roi_gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY)
                roi_gray = cv2.GaussianBlur(roi_gray, (3, 3), 0)
                edges = cv2.Canny(roi_gray, 50, 150)
                edge_strength = (edges > 0).mean(axis=0)
                track_cols = edge_strength > 0.02
                run = _longest_true_run(track_cols)
                if not run:
                    bar_details.append({"row": idx, "error": "no_track"})
                    continue
                a, b = run
                track_len = b - a
                if track_len < 80:
                    bar_details.append({"row": idx, "error": "track_too_short", "track_len": int(track_len)})
                    continue

                roi_hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
                h_roi, w_roi = roi_hsv.shape[:2]
                yb0 = int(h_roi * 0.2)
                yb1 = int(h_roi * 0.8)
                s_band = roi_hsv[yb0:yb1, :, 1].astype(np.float32)
                v_band = roi_hsv[yb0:yb1, :, 2].astype(np.float32)
                sat_mean = s_band.mean(axis=0)
                val_mean = v_band.mean(axis=0)

                sat_seg = sat_mean[a:b]
                if sat_seg.size == 0:
                    bar_details.append({"row": idx, "error": "empty_track"})
                    continue
                val_seg = val_mean[a:b]

                sat_u8 = np.clip(sat_seg, 0, 255).astype(np.uint8).reshape(1, -1)
                otsu_thr, _ = cv2.threshold(sat_u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                otsu_thr = float(otsu_thr)
                s_filled_min = 45.0
                s_empty_max = 45.0
                s_thr = float(max(otsu_thr, s_filled_min))
                filled_seg = (sat_seg > s_thr) & (val_seg > 80.0)
                empty_seg = (sat_seg <= s_empty_max) & (val_seg > 130.0)
                empty_seg_s = _smooth_binary_1d(empty_seg.astype(np.uint8), close_w=11, open_w=5)
                filled_seg_s = _smooth_binary_1d(filled_seg.astype(np.uint8), close_w=21, open_w=1)

                filled_len = 0
                m = filled_seg_s.astype(np.uint8).reshape(-1)
                if m.size and m.max() > 0:
                    padded = np.pad(m.astype(np.int16), (1, 1), constant_values=0)
                    diff = np.diff(padded)
                    starts = np.where(diff == 1)[0]
                    ends = np.where(diff == -1)[0]
                    n = min(starts.size, ends.size)
                    starts = starts[:n]
                    ends = ends[:n]
                    if n:
                        cell_w = max(6, int(track_len / 20.0))
                        min_run = max(6, int(cell_w * 0.5))
                        best_i = None
                        best_end = -1
                        best_len = -1
                        for i in range(n):
                            ln = int(ends[i] - starts[i])
                            if ln < min_run:
                                continue
                            e = int(ends[i])
                            if e > best_end or (e == best_end and ln > best_len):
                                best_end = e
                                best_len = ln
                                best_i = i
                        if best_i is None:
                            best_i = int(np.argmax((ends - starts).astype(np.int32)))
                        filled_len = int(ends[best_i])

                ratio = float(filled_len) / float(track_len)
                raw = ratio * 20.0
                cell_w = max(6, int(track_len / 20.0))
                tail_w = max(6, int(cell_w * 0.8))
                tail_l = int(max(0, track_len - tail_w))
                tail_filled = float(np.mean(filled_seg_s[tail_l:])) if track_len > 0 else 0.0
                tail_empty = float(np.mean(empty_seg_s[tail_l:])) if track_len > 0 else 0.0
                near_end = filled_len >= int(track_len) - max(2, int(cell_w * 0.25))
                if near_end and tail_filled >= 0.85 and tail_empty <= 0.15:
                    grids = 20
                elif raw >= 19.0:
                    grids = int(np.floor(raw + 1e-6))
                else:
                    grids = int(np.floor(raw + 0.5))
                if is_full_by_text:
                    grids = 20
                grids = int(max(0, min(20, grids)))
                stats.append(grids)

                x_track_l = x0 + a
                x_track_r = x0 + b
                x_fill = x0 + a + filled_len
                cv2.rectangle(debug_bar, (x0, y0), (x1, y1), (255, 0, 0), 1)
                cv2.line(debug_bar, (x_track_l, y0), (x_track_l, y1), (0, 255, 0), 2)
                cv2.line(debug_bar, (x_track_r, y0), (x_track_r, y1), (0, 255, 0), 2)
                cv2.line(debug_bar, (x_fill, y0), (x_fill, y1), (0, 0, 255), 2)
                cv2.putText(debug_bar, str(grids), (x_track_r + 6, int(y_center) + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 3)
                cv2.putText(debug_bar, str(grids), (x_track_r + 6, int(y_center) + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 1)

                bar_details.append({
                    "row": idx,
                    "roi": [int(x0), int(y0), int(x1 - x0), int(y1 - y0)],
                    "track": [int(a), int(b)],
                    "track_len": int(track_len),
                    "filled_len": int(filled_len),
                    "ratio": float(ratio),
                    "grids": int(grids),
                    "ratio_text": str(r.get("text", "")),
                    "ratio_cur": float(ratio_cur) if ratio_cur is not None else None,
                    "ratio_max": float(ratio_max) if ratio_max is not None else None,
                    "full_by_text": bool(is_full_by_text),
                })

            cv2.imwrite(debug_bar_filename, debug_bar)
            if len(stats) == 5:
                life, phys_atk, mag_atk, mag_def, phys_def = stats
                score_top = (life + phys_atk) * 0.625
                score_bottom = (mag_atk + mag_def + phys_def) * 1.25
                score_float = float(score_top + score_bottom)
                score_int = int(np.floor(score_float + 1e-6))
                return {
                    "ok": True,
                    "method": "bar_v2",
                    "stats": stats,
                    "score": score_float,
                    "score_float": score_float,
                    "score_int": score_int,
                    "debug_image": os.path.basename(debug_bar_filename),
                    "debug_mask_image": os.path.basename(debug_mask_filename) if os.path.exists(debug_mask_filename) else None,
                    "rows_found": 5,
                    "bar_details": bar_details,
                }

            return {
                "ok": False,
                "method": "bar_v2",
                "stats": [0, 0, 0, 0, 0],
                "score": 0,
                "error": "未能从5行资质条中稳定计算格子数",
                "debug_image": os.path.basename(debug_bar_filename) if os.path.exists(debug_bar_filename) else None,
                "debug_mask_image": os.path.basename(debug_mask_filename) if os.path.exists(debug_mask_filename) else None,
                "rows_found": 5,
                "bar_details": bar_details,
            }

        # ---------------------------------------------------------
        # Step 2: Segment "Tracks"
        # ---------------------------------------------------------
        # Mask 1: Colored (S > 45) - Increased slightly to be safer
        mask_colored = cv2.inRange(hsv, (0, 45, 50), (180, 255, 255))
        
        # Mask 2: Gray Track (S <= 45, 100 < V < 240)
        # Note: In OpenCV inRange is inclusive.
        # We need to make sure they don't overlap.
        # But `inRange` creates binary mask.
        # Let's define Empty strictly.
        
        mask_gray_raw = cv2.inRange(hsv, (0, 0, 100), (180, 45, 240))
        
        # Combine
        mask_track = cv2.bitwise_or(mask_colored, mask_gray_raw)
        
        kernel_h = cv2.getStructuringElement(cv2.MORPH_RECT, (20, 3))
        mask_track = cv2.morphologyEx(mask_track, cv2.MORPH_CLOSE, kernel_h)
        mask_track = cv2.morphologyEx(mask_track, cv2.MORPH_OPEN, np.ones((3,3), np.uint8))
        
        cv2.imwrite(debug_mask_filename, mask_track)

        # ---------------------------------------------------------
        # Step 3: Find 5 Bars via Contours
        # ---------------------------------------------------------
        contours, _ = cv2.findContours(mask_track, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        
        candidates = []
        for cnt in contours:
            x, y, w_bar, h_bar = cv2.boundingRect(cnt)
            aspect_ratio = w_bar / float(h_bar)
            if w_bar > w_crop * 0.3 and 15 < h_bar < 80 and aspect_ratio > 5:
                candidates.append((x, y, w_bar, h_bar))
                
        candidates.sort(key=lambda b: b[1])
        
        merged_bars = []
        if candidates:
            current = candidates[0]
            for next_bar in candidates[1:]:
                if abs(next_bar[1] - current[1]) < 30:
                     min_x = min(current[0], next_bar[0])
                     min_y = min(current[1], next_bar[1])
                     max_x = max(current[0] + current[2], next_bar[0] + next_bar[2])
                     max_y = max(current[1] + current[3], next_bar[1] + next_bar[3])
                     current = (min_x, min_y, max_x - min_x, max_y - min_y)
                else:
                    merged_bars.append(current)
                    current = next_bar
            merged_bars.append(current)
            
        if len(merged_bars) > 5:
             merged_bars.sort(key=lambda b: b[2], reverse=True)
             final_bars = merged_bars[:5]
             final_bars.sort(key=lambda b: b[1])
        else:
             final_bars = merged_bars
             
        # ---------------------------------------------------------
        # Step 4: Measure by Strict Column Classification
        # ---------------------------------------------------------
        results = []
        bar_details = []
        
        for i, (x, y, w_bar, h_bar) in enumerate(final_bars):
            roi_hsv = hsv[y:y+h_bar, x:x+w_bar]
            
            # Re-generate masks for ROI
            # Filled: S > 45
            mask_roi_filled = cv2.inRange(roi_hsv, (0, 45, 0), (180, 255, 255))
            
            # Empty: S <= 45 AND 100 < V < 240
            mask_roi_empty = cv2.inRange(roi_hsv, (0, 0, 100), (180, 45, 240))
            
            col_filled = np.zeros((w_bar,), dtype=np.uint8)
            col_empty = np.zeros((w_bar,), dtype=np.uint8)

            len_filled = 0
            len_empty = 0
            
            # Threshold: > 5% pixels
            pixel_threshold = max(3, int(h_bar * 0.05))
            
            for c in range(w_bar):
                n_filled = cv2.countNonZero(mask_roi_filled[:, c])
                n_empty = cv2.countNonZero(mask_roi_empty[:, c])
                
                is_filled = n_filled > pixel_threshold
                is_empty = n_empty > pixel_threshold
                
                # Strict Mutual Exclusion Logic
                if is_filled:
                    # Even if is_empty is True (mixed column), Filled takes priority
                    len_filled += 1
                    col_filled[c] = 1
                    cv2.line(debug_img, (x+c, y), (x+c, y+h_bar), (0, 255, 0), 1)
                elif is_empty:
                    # Only empty if NOT filled
                    len_empty += 1
                    col_empty[c] = 1
                    cv2.line(debug_img, (x+c, y), (x+c, y+h_bar), (0, 0, 255), 1)
                else:
                    # Neither (Icon, Text, Background)
                    pass
            
            total_track_len = len_filled + len_empty
            
            if total_track_len > 10:
                ratio = float(len_filled) / float(total_track_len)
                raw = ratio * 20.0
                cell_w = max(6, int(total_track_len / 20.0))
                tail_w = max(6, int(cell_w * 0.8))
                tail_filled = float(np.mean(col_filled[-tail_w:])) if w_bar > 0 else 0.0
                tail_empty = float(np.mean(col_empty[-tail_w:])) if w_bar > 0 else 0.0
                near_end = len_filled >= int(total_track_len) - max(2, int(cell_w * 0.25))
                if near_end and tail_filled >= 0.85 and tail_empty <= 0.15:
                    grids = 20
                elif raw >= 19.0:
                    grids = int(np.floor(raw + 1e-6))
                else:
                    grids = int(np.floor(raw + 0.5))
                grids = int(max(0, min(20, grids)))
            else:
                ratio = 0.0
                grids = 0
                
            results.append(grids)
            bar_details.append({
                "bbox": [int(x), int(y), int(w_bar), int(h_bar)],
                "len_filled": int(len_filled),
                "len_empty": int(len_empty),
                "total_track_len": int(total_track_len),
                "ratio": float(ratio),
                "grids": int(grids),
            })
            cv2.putText(debug_img, f"{grids:.2f}", (x, y-5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)

        cv2.imwrite(debug_filename, debug_img)

        bar_ok = True
        if len(final_bars) != 5 or len(results) != 5:
            bar_ok = False
        else:
            for d in bar_details:
                w_bar = d["bbox"][2]
                min_track = max(12, int(w_bar * 0.20))
                if d["total_track_len"] < min_track:
                    bar_ok = False
                    break

        if not bar_ok:
            return {
                "ok": False,
                "method": "bar",
                "stats": [0, 0, 0, 0, 0],
                "score": 0,
                "error": "未能可靠识别到5条资质的数值或轨道长度不足",
                "debug_image": os.path.basename(debug_filename),
                "debug_mask_image": os.path.basename(debug_mask_filename),
                "bars_found": int(len(final_bars)),
                "bar_details": bar_details,
            }

        life, phys_atk, mag_atk, mag_def, phys_def = results
        score_top = (life + phys_atk) * 0.625
        score_bottom = (mag_atk + mag_def + phys_def) * 1.25
        score_float = float(score_top + score_bottom)
        score_int = int(np.floor(score_float + 1e-6))

        return {
            "ok": True,
            "method": "bar",
            "stats": [life, phys_atk, mag_atk, mag_def, phys_def],
            "score": score_float,
            "score_float": score_float,
            "score_int": score_int,
            "debug_image": os.path.basename(debug_filename),
            "debug_mask_image": os.path.basename(debug_mask_filename),
            "bars_found": int(len(final_bars)),
            "bar_details": bar_details,
        }

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        return {
            "ok": False,
            "stats": [0, 0, 0, 0, 0],
            "score": 0,
            "error": str(e)
        }
