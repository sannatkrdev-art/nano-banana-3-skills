# Apple Vision helpers (macOS only, no network): person matte, general subject matte, face boxes.
# Needs pyobjc-framework-Vision and pyobjc-framework-Quartz. Every function takes a PNG/JPEG path and
# returns numpy arrays at the picture's own size, or None when Vision finds nothing.
import numpy as np

try:
    import Quartz
    import Vision
    from Foundation import NSURL
    HAVE_VISION = True
except Exception:  # not macOS, or pyobjc missing
    HAVE_VISION = False


def _cg(path):
    src = Quartz.CGImageSourceCreateWithURL(NSURL.fileURLWithPath_(path), None)
    if src is None:
        raise RuntimeError('Vision could not open ' + path)
    return Quartz.CGImageSourceCreateImageAtIndex(src, 0, None)


def _pb_to_array(pb):
    Quartz.CVPixelBufferLockBaseAddress(pb, 0)
    try:
        w, h = Quartz.CVPixelBufferGetWidth(pb), Quartz.CVPixelBufferGetHeight(pb)
        stride = Quartz.CVPixelBufferGetBytesPerRow(pb)
        fmt = Quartz.CVPixelBufferGetPixelFormatType(pb)
        base = Quartz.CVPixelBufferGetBaseAddress(pb)
        raw = base.as_buffer(stride * h)
        if fmt == Quartz.kCVPixelFormatType_OneComponent8:
            a = np.frombuffer(raw, np.uint8).reshape(h, stride)[:, :w].astype(np.float32) / 255.0
        elif fmt == Quartz.kCVPixelFormatType_OneComponent32Float:
            a = np.frombuffer(raw, np.float32).reshape(h, stride // 4)[:, :w].copy()
        else:
            raise RuntimeError('unexpected Vision mask pixel format %d' % fmt)
        return np.clip(a, 0, 1)
    finally:
        Quartz.CVPixelBufferUnlockBaseAddress(pb, 0)


def _resize(a, W, H):
    import cv2
    return cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC).clip(0, 1)


def person_matte(path):
    """Soft 0..1 matte of all people (Vision person segmentation, accurate). None if no person."""
    if not HAVE_VISION:
        return None
    cg = _cg(path)
    W, H = Quartz.CGImageGetWidth(cg), Quartz.CGImageGetHeight(cg)
    req = Vision.VNGeneratePersonSegmentationRequest.alloc().initWithCompletionHandler_(None)
    req.setQualityLevel_(Vision.VNGeneratePersonSegmentationRequestQualityLevelAccurate)
    req.setOutputPixelFormat_(Quartz.kCVPixelFormatType_OneComponent8)
    h = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None)
    ok, err = h.performRequests_error_([req], None)
    if not ok or not req.results():
        return None
    m = _resize(_pb_to_array(req.results()[0].pixelBuffer()), W, H)
    return m if (m > 0.5).mean() > 0.003 else None


def subject_matte(path):
    """Soft matte of the main foreground subjects (Vision 'lift subject', macOS 14+). None if nothing."""
    if not HAVE_VISION or not hasattr(Vision, 'VNGenerateForegroundInstanceMaskRequest'):
        return None
    cg = _cg(path)
    W, H = Quartz.CGImageGetWidth(cg), Quartz.CGImageGetHeight(cg)
    req = Vision.VNGenerateForegroundInstanceMaskRequest.alloc().initWithCompletionHandler_(None)
    h = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None)
    ok, err = h.performRequests_error_([req], None)
    if not ok or not req.results():
        return None
    obs = req.results()[0]
    pb, err = obs.generateScaledMaskForImageForInstances_fromRequestHandler_error_(obs.allInstances(), h, None)
    if pb is None:
        return None
    m = _resize(_pb_to_array(pb), W, H)
    return m if (m > 0.5).mean() > 0.003 else None


def face_boxes(path):
    """List of face boxes [x, y, w, h] in pixels, top-left origin."""
    if not HAVE_VISION:
        return []
    cg = _cg(path)
    W, H = Quartz.CGImageGetWidth(cg), Quartz.CGImageGetHeight(cg)
    req = Vision.VNDetectFaceRectanglesRequest.alloc().initWithCompletionHandler_(None)
    h = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg, None)
    ok, err = h.performRequests_error_([req], None)
    out = []
    for r in (req.results() or []):
        b = r.boundingBox()
        x, y, w, hh = b.origin.x * W, (1 - b.origin.y - b.size.height) * H, b.size.width * W, b.size.height * H
        out.append([int(x), int(y), int(w), int(hh)])
    return out
