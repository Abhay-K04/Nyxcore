/**
 * OmenFLUX — HSV colour wheel
 * Crisp on high-DPI screens, works with mouse, touch and pen (pointer events),
 * and with the keyboard: arrows turn the hue / change saturation, Shift for bigger steps.
 */

class ColorWheel {
    constructor(canvasId, onChangeCallback) {
        this.canvas = document.getElementById(canvasId);
        this.ctx = this.canvas.getContext("2d");
        this.onChange = onChangeCallback;

        this.hue = 0.0;        // 0 - 360
        this.saturation = 1.0; // 0 - 1
        this.value = 1.0;      // 0 - 1

        this.isDragging = false;
        this._wheelCache = null;
        this._wheelCacheKey = "";

        this.init();
    }

    init() {
        this.resize();
        this.setupEvents();
        if (window.ResizeObserver) {
            new ResizeObserver(() => this.resize()).observe(this.canvas);
        }
    }

    /** Match the canvas backing store to its CSS size x devicePixelRatio. */
    resize() {
        const cssSize = Math.round(this.canvas.getBoundingClientRect().width) || this.canvas.width;
        const dpr = window.devicePixelRatio || 1;
        const px = Math.max(40, Math.round(cssSize * dpr));
        if (this.canvas.width !== px || this.canvas.height !== px) {
            this.canvas.width = px;
            this.canvas.height = px;
            this._wheelCacheKey = "";
        }
        this.drawWheel();
    }

    _renderWheelImage(size, value) {
        const key = `${size}:${value.toFixed(3)}`;
        if (this._wheelCacheKey === key && this._wheelCache) return this._wheelCache;

        const image = this.ctx.createImageData(size, size);
        const data = image.data;
        const c = size / 2;
        const radius = c - 1;
        for (let y = 0; y < size; y++) {
            for (let x = 0; x < size; x++) {
                const dx = x + 0.5 - c;
                const dy = y + 0.5 - c;
                const dist = Math.sqrt(dx * dx + dy * dy);
                if (dist > radius + 1) continue;
                let angle = Math.atan2(dy, dx) * (180 / Math.PI);
                if (angle < 0) angle += 360;
                const sat = Math.min(1, dist / radius);
                const [r, g, b] = this.hsvToRgb(angle, sat, value);
                const idx = (y * size + x) * 4;
                data[idx] = r;
                data[idx + 1] = g;
                data[idx + 2] = b;
                // Soft 1px anti-aliased edge
                data[idx + 3] = dist <= radius ? 255 : Math.round(255 * (radius + 1 - dist));
            }
        }
        this._wheelCache = image;
        this._wheelCacheKey = key;
        return image;
    }

    drawWheel() {
        const { ctx } = this;
        const size = this.canvas.width;
        const dpr = window.devicePixelRatio || 1;
        const c = size / 2;
        const radius = c - 1;

        ctx.clearRect(0, 0, size, size);
        ctx.putImageData(this._renderWheelImage(size, this.value), 0, 0);

        // Selector handle
        const selAngle = this.hue * (Math.PI / 180);
        const selDist = this.saturation * radius;
        const hx = c + Math.cos(selAngle) * selDist;
        const hy = c + Math.sin(selAngle) * selDist;

        ctx.beginPath();
        ctx.arc(hx, hy, 9 * dpr, 0, Math.PI * 2);
        ctx.fillStyle = this.getHex();
        ctx.fill();
        ctx.lineWidth = 3 * dpr;
        ctx.strokeStyle = "#FFFFFF";
        ctx.stroke();
        ctx.beginPath();
        ctx.arc(hx, hy, 10.5 * dpr, 0, Math.PI * 2);
        ctx.lineWidth = 1 * dpr;
        ctx.strokeStyle = "rgba(0,0,0,0.45)";
        ctx.stroke();

        this.canvas.setAttribute(
            "aria-valuetext",
            `Hue ${Math.round(this.hue)} degrees, saturation ${Math.round(this.saturation * 100)} percent`
        );
    }

    _emit() {
        if (this.onChange) {
            const [r, g, b] = this.getRgb();
            this.onChange(r, g, b);
        }
    }

    setupEvents() {
        const handleMove = (e) => {
            const rect = this.canvas.getBoundingClientRect();
            const radius = rect.width / 2;
            const x = e.clientX - rect.left - radius;
            const y = e.clientY - rect.top - radius;

            let angle = Math.atan2(y, x) * (180 / Math.PI);
            if (angle < 0) angle += 360;
            const dist = Math.sqrt(x * x + y * y);

            this.hue = angle;
            this.saturation = Math.min(1.0, dist / radius);
            this.drawWheel();
            this._emit();
        };

        this.canvas.addEventListener("pointerdown", (e) => {
            this.isDragging = true;
            this.canvas.setPointerCapture(e.pointerId);
            handleMove(e);
        });
        this.canvas.addEventListener("pointermove", (e) => {
            if (this.isDragging) handleMove(e);
        });
        const stop = () => { this.isDragging = false; };
        this.canvas.addEventListener("pointerup", stop);
        this.canvas.addEventListener("pointercancel", stop);

        this.canvas.addEventListener("keydown", (e) => {
            const big = e.shiftKey;
            let handled = true;
            switch (e.key) {
                case "ArrowLeft": this.hue = (this.hue + 360 - (big ? 15 : 3)) % 360; break;
                case "ArrowRight": this.hue = (this.hue + (big ? 15 : 3)) % 360; break;
                case "ArrowUp": this.saturation = Math.min(1, this.saturation + (big ? 0.1 : 0.02)); break;
                case "ArrowDown": this.saturation = Math.max(0, this.saturation - (big ? 0.1 : 0.02)); break;
                default: handled = false;
            }
            if (handled) {
                e.preventDefault();
                e.stopPropagation();
                this.drawWheel();
                this._emit();
            }
        });
    }

    setValue(val) {
        this.value = Math.max(0.0, Math.min(1.0, val));
        this.drawWheel();
        this._emit();
    }

    setColorRgb(r, g, b) {
        const [h, s, v] = this.rgbToHsv(r, g, b);
        // Keep the current hue for greys so the handle doesn't jump to red.
        if (s > 0.001) this.hue = h;
        this.saturation = s;
        this.value = v;
        this.drawWheel();
    }

    getRgb() {
        return this.hsvToRgb(this.hue, this.saturation, this.value);
    }

    getHex() {
        const [r, g, b] = this.getRgb();
        return "#" + [r, g, b].map(x => x.toString(16).padStart(2, "0")).join("");
    }

    hsvToRgb(h, s, v) {
        const c = v * s;
        const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
        const m = v - c;
        let r = 0, g = 0, b = 0;

        if (h < 60) { r = c; g = x; b = 0; }
        else if (h < 120) { r = x; g = c; b = 0; }
        else if (h < 180) { r = 0; g = c; b = x; }
        else if (h < 240) { r = 0; g = x; b = c; }
        else if (h < 300) { r = x; g = 0; b = c; }
        else { r = c; g = 0; b = x; }

        return [
            Math.round((r + m) * 255),
            Math.round((g + m) * 255),
            Math.round((b + m) * 255)
        ];
    }

    rgbToHsv(r, g, b) {
        r /= 255; g /= 255; b /= 255;
        const max = Math.max(r, g, b);
        const min = Math.min(r, g, b);
        const d = max - min;
        let h = 0;
        const s = max === 0 ? 0 : d / max;
        const v = max;

        if (max !== min) {
            switch (max) {
                case r: h = (g - b) / d + (g < b ? 6 : 0); break;
                case g: h = (b - r) / d + 2; break;
                case b: h = (r - g) / d + 4; break;
            }
            h *= 60;
        }

        return [h, s, v];
    }
}
