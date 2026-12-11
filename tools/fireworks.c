// ดอกไม้ไฟจำลอง (สร้างเองทั้งหมด ไม่มีลิขสิทธิ์ใคร) -> เฟรม RGB 540x960 ออกทาง stdout ให้ ffmpeg ขยายเป็น 1080x1920
// เหตุการณ์เสียง (ยิง/ระเบิด/แตกประกาย) เขียนลงไฟล์ events เพื่อให้ Python สังเคราะห์เสียงตรงจังหวะ
// ใช้: ./fireworks <วินาที> <seed> <ธีม 0-3> <events.txt> | ffmpeg ...
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define W 540
#define H 960
#define FPS 30
#define MAXP 60000
#define QW (W / 4)
#define QH (H / 4)

typedef struct { float x, y, vx, vy, life, max, r, g, b, drag, bright; int kind, split, strobe, rocket; float tx; } P;
static P ps[MAXP];
static int np = 0;
static float fw[H][W][3], bg[H][W][3], q1[QH][QW][3], q2[QH][QW][3];
static unsigned char out[H][W][3];
static unsigned int rs = 1;
static float frand(void) { rs = rs * 1664525u + 1013904223u; return (rs >> 8) / 16777216.0f; }
static float rr(float a, float b) { return a + (b - a) * frand(); }
static unsigned int rs2 = 99;  // สุ่มชุดที่ 2 (ควัน/ประกายย่อย) ไม่ให้กระทบสี/รูปทรงเดิมของ seed
static float frand2(void) { rs2 = rs2 * 22695477u + 1u; return (rs2 >> 8) / 16777216.0f; }
static float rr2(float a, float b) { return a + (b - a) * frand2(); }
static float slow = 1.0f;
typedef struct { float x, y, r, a, vx, vy; } S;
static S sm[400]; static int ns = 0;
static float smk[QH][QW];
static FILE *ev;
static float HOR = H * 0.74f, flash = 0, fr = 0, fg = 0, fb = 0;

static void hsv(float h, float s, float v, float *r, float *g, float *b) {
  h = fmodf(h, 1.0f) * 6; int i = (int)h; float f = h - i, p = v * (1 - s), q = v * (1 - s * f), t = v * (1 - s * (1 - f));
  switch (i % 6) { case 0: *r = v; *g = t; *b = p; break; case 1: *r = q; *g = v; *b = p; break; case 2: *r = p; *g = v; *b = t; break;
    case 3: *r = p; *g = q; *b = v; break; case 4: *r = t; *g = p; *b = v; break; default: *r = v; *g = p; *b = q; }
}
static P *add(void) { if (np >= MAXP) return NULL; P *p = &ps[np++]; memset(p, 0, sizeof(P)); return p; }

static float PAL[8][3];
static int theme = 0, mode = 0; // mode 1 = ลูกเดียวใหญ่ๆ พื้นหลังมืดสนิท
static void palette(int th) {
  float base[4][8] = {{0.0f, 0.08f, 0.13f, 0.33f, 0.55f, 0.62f, 0.78f, 0.92f},   // หลากสี
                      {0.08f, 0.10f, 0.12f, 0.0f, 0.95f, 0.11f, 0.06f, 0.13f},   // ทองแดง (ตรุษจีน/หรูหรา)
                      {0.55f, 0.6f, 0.65f, 0.75f, 0.85f, 0.5f, 0.92f, 0.7f},     // ฟ้าม่วงชมพู
                      {0.0f, 0.33f, 0.13f, 0.6f, 0.0f, 0.33f, 0.13f, 0.6f}};     // แดงเขียวทองฟ้า (คริสต์มาส/ปีใหม่)
  for (int i = 0; i < 8; i++) hsv(base[th][i], 0.85f, 1.0f, &PAL[i][0], &PAL[i][1], &PAL[i][2]);
}

static void launch(float t, float x, float apex, int kind) {
  P *p = add(); if (!p) return;
  p->x = x; p->y = H * 0.76f; p->rocket = 1; p->kind = kind;
  float h = p->y - apex; p->vy = -sqrtf(2 * 300.0f * h); p->vx = rr(-12, 12);
  p->life = 0; p->max = 9; p->r = 1; p->g = 0.75f; p->b = 0.4f; p->drag = 1; p->bright = 0.9f;
  fprintf(ev, "%.3f launch %.2f\n", t, x / W);
}

static void burst(float t, P *rk) {
  int k = rk->kind; float x = rk->x, y = rk->y;
  int c1 = (int)rr(0, 8), c2 = (int)rr(0, 8);
  float *C1 = PAL[c1], *C2 = PAL[c2];
  int n = 160 + (int)rr(0, 120); float sp = rr(175, 265);
  if (k == 2) { n = 140; sp = rr(110, 160); }  // willow
  if (k == 5) n = 220;
  if (mode == 1) { n = 1100 + (int)rr(0, 300); sp = rr(430, 500); if (k == 2) sp = rr(330, 380); }
  for (int i = 0; i < n; i++) {
    P *p = add(); if (!p) break;
    float a = 6.2831853f * i / n + rr(-0.02f, 0.02f), v = sp, z = 1;
    if (k == 0 || k == 1 || k == 2 || k == 6 || k == 7) { // ทรงกลม 3 มิติ: สุ่มบนผิวทรงกลมแล้วฉายลงจอ
      float u = rr(-1, 1), th = rr(0, 6.2831853f); float s = sqrtf(1 - u * u);
      p->vx = v * s * cosf(th); p->vy = v * u; z = s * sinf(th);
    } else if (k == 3) { // วงแหวนเอียง
      float tilt = rk->tx; p->vx = v * cosf(a); p->vy = v * sinf(a) * tilt;
    } else if (k == 4) { // หัวใจ
      float tt = a; float hx = 16 * powf(sinf(tt), 3), hy = -(13 * cosf(tt) - 5 * cosf(2 * tt) - 2 * cosf(3 * tt) - cosf(4 * tt));
      p->vx = hx * v / 17; p->vy = hy * v / 17;
    } else { // ปาล์ม: กิ่งหนาไม่กี่เส้น
      int arms = 9; int arm = i % arms; float aa = 6.2831853f * arm / arms + rr(-0.05f, 0.05f);
      float vv = v * rr(0.55f, 1.05f); p->vx = vv * cosf(aa); p->vy = vv * sinf(aa) - 30;
    }
    p->x = x; p->y = y; p->vx += rk->vx * 0.3f;
    float mix = (k == 1 || k == 6) && (i & 1) ? 1 : 0;
    float *C = mix ? C2 : C1;
    p->r = C[0]; p->g = C[1]; p->b = C[2];
    p->drag = 0.965f; p->max = rr(1.6f, 2.4f); p->bright = 1.0f + 0.4f * z;
    if (k == 2) { p->r = 1; p->g = 0.72f; p->b = 0.3f; p->drag = 0.94f; p->max = rr(3.2f, 4.2f); p->kind = 2; }
    if (k == 5) { p->r = 1; p->g = 0.8f; p->b = 0.45f; p->max = rr(2.0f, 2.8f); p->kind = 2; }
    if (k == 6) p->split = 1;           // แตกซ้ำ (crossette)
    if (k == 7) { p->strobe = 1; p->r = p->g = p->b = 1; p->max = rr(2.2f, 3.0f); } // ประกายระยิบ
    if (mode == 1) { p->max = rr(4.2f, 5.6f); p->drag = k == 2 ? 0.955f : 0.968f; p->bright *= 1.7f; }
  }
  if (mode == 1) for (int i = 0; i < 160 && ns < 400; i++) { // ควันพลุ: กลุ่มควันจางๆ ที่แสงพลุส่อง
    float a = rr2(0, 6.2831853f), d = rr2(0, 1); d = sqrtf(d);
    S *q = &sm[ns++]; q->x = x + cosf(a) * d * 20; q->y = y + sinf(a) * d * 20; q->r = rr2(6, 14); q->a = rr2(0.5f, 1.0f);
    q->vx = cosf(a) * d * rr2(150, 280) + rr2(-10, 10); q->vy = sinf(a) * d * rr2(150, 280); }
  // แฟลชส่องฟ้า
  flash = fmaxf(flash, 0.55f); fr = C1[0]; fg = C1[1]; fb = C1[2];
  fprintf(ev, "%.3f boom %.2f %d\n", t, x / W, k);
  if (k == 7 || k == 6) fprintf(ev, "%.3f crackle %.2f\n", t + 0.6f, x / W);
}

static float KI = 1.0f;  // ชดเชยความสว่างเมื่อสโลว์ (หางจางช้าลง = สะสมแสงมากขึ้น)
static void splat(float x, float y, float r, float g, float b) {
  r *= KI; g *= KI; b *= KI;
  int ix = (int)floorf(x), iy = (int)floorf(y); float fx = x - ix, fy = y - iy;
  float w[4] = {(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy};
  int dx[4] = {0, 1, 0, 1}, dy[4] = {0, 0, 1, 1};
  for (int k = 0; k < 4; k++) {
    int xx = ix + dx[k], yy = iy + dy[k];
    if (xx < 0 || yy < 0 || xx >= W || yy >= HOR) continue;
    fw[yy][xx][0] += r * w[k]; fw[yy][xx][1] += g * w[k]; fw[yy][xx][2] += b * w[k];
  }
}

static void make_bg(void) {
  if (mode == 1) { // มืดสนิท มีไล่สีจางๆ ดาวน้อยมาก ไม่มีเมือง/น้ำ
    HOR = H;
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { float t = (float)y / H; bg[y][x][0] = 0.004f + 0.006f * t; bg[y][x][1] = 0.004f + 0.006f * t; bg[y][x][2] = 0.010f + 0.012f * t; }
    for (int i = 0; i < 40; i++) { int x = (int)rr(0, W), y = (int)rr(0, H); float v = rr(0.05f, 0.18f); bg[y][x][0] += v; bg[y][x][1] += v; bg[y][x][2] += v; }
    return;
  }
  // ท้องฟ้ากลางคืนไล่สี + ดาว + เส้นขอบฟ้าเมือง (สุ่ม) + ผิวน้ำ
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
    float t = (float)y / HOR; if (t > 1) t = 1;
    bg[y][x][0] = 0.010f + 0.035f * t; bg[y][x][1] = 0.012f + 0.03f * t; bg[y][x][2] = 0.04f + 0.07f * t;
  }
  for (int i = 0; i < 260; i++) { int x = (int)rr(0, W), y = (int)rr(0, HOR * 0.8f); float v = rr(0.15f, 0.6f); bg[y][x][0] += v; bg[y][x][1] += v; bg[y][x][2] += v * 1.1f; }
  int x = 0;
  while (x < W) {
    int bw = (int)rr(14, 46), bh = (int)rr(18, 120); if (frand() < 0.12f) bh += (int)rr(60, 140);
    for (int xx = x; xx < x + bw && xx < W; xx++) for (int y = (int)HOR - bh; y < (int)HOR; y++) {
      bg[y][xx][0] = 0.012f; bg[y][xx][1] = 0.013f; bg[y][xx][2] = 0.022f;
      if (((xx - x) % 6 == 3) && ((y - (int)HOR + bh) % 9 == 4) && frand() < 0.35f) { bg[y][xx][0] = 0.55f; bg[y][xx][1] = 0.42f; bg[y][xx][2] = 0.2f; }
    }
    x += bw + (int)rr(0, 4);
  }
}

int main(int argc, char **argv) {
  float dur = argc > 1 ? atof(argv[1]) : 30; rs = argc > 2 ? atoi(argv[2]) : 1; theme = argc > 3 ? atoi(argv[3]) % 4 : 0;
  ev = fopen(argc > 4 ? argv[4] : "events.txt", "w");
  mode = argc > 5 ? atoi(argv[5]) : 0;
  slow = argc > 6 ? atof(argv[6]) : 1.0f; if (slow < 1) slow = 1;
  palette(theme); make_bg();
  int N = (int)(dur * FPS); float next = 0.4f; float dt = 1.0f / FPS / slow; float vt = 0;
  for (int f = 0; f < N; f++) {
    float t = f * (1.0f / FPS); vt = t;
    // ตารางยิง: ช่วงแรกทีละลูก ค่อยๆ ถี่ขึ้น ช่วงท้าย (6 วิ) เป็นไฟนาเล่ยิงรัว
    int finale = t > dur - 7.5f && t < dur - 1.5f;
    if (mode == 1) { // ลูกเดียว: ยิงจากล่างกลางจอ แตกกลางจอเต็มเฟรม
      if (f == (int)(0.4f * FPS)) {
        int ks[6] = {0, 1, 2, 6, 7, 1}; int kind = ks[(int)rr(0, 6)];
        launch(t, W * rr(0.46f, 0.54f), H * rr(0.36f, 0.42f), kind); ps[np - 1].y = H * 1.02f;
        float h = ps[np - 1].y - H * 0.39f; ps[np - 1].vy = -sqrtf(2 * 300.0f * h); ps[np - 1].vx = rr(-6, 6);
      }
      next = 1e9;
    }
    if (t >= next) {
      int shots = finale ? 2 + (int)rr(0, 3) : (frand() < 0.25f ? 2 : 1);
      for (int s = 0; s < shots; s++) {
        int kind = (int)rr(0, 8); if (finale && frand() < 0.4f) kind = frand() < 0.5f ? 2 : 7;
        P *dummy = NULL; (void)dummy;
        launch(t, rr(W * 0.15f, W * 0.85f), rr(H * 0.12f, H * 0.46f), kind);
        ps[np - 1].tx = rr(0.25f, 0.6f);
      }
      next = t + (finale ? rr(0.18f, 0.35f) : rr(0.4f, 0.95f) * (1.1f - 0.35f * t / dur));
    }
    // จางรอยเดิม (ทำให้เกิดหางประกาย)
    float dk0 = mode == 1 ? 0.86f : 0.80f, dk = powf(dk0, 1.0f / slow); KI = (1 - dk) / (1 - dk0);
    for (int y = 0; y < HOR; y++) for (int x = 0; x < W; x++) { fw[y][x][0] *= dk; fw[y][x][1] *= dk; fw[y][x][2] *= dk; }
    int nn = 0;
    for (int i = 0; i < np; i++) {
      P *p = &ps[i];
      p->life += dt;
      if (p->rocket) {
        p->vy += 300.0f * dt; p->x += p->vx * dt; p->y += p->vy * dt;
        splat(p->x, p->y, 1.2f, 0.9f, 0.55f);
        P *sp = add(); if (sp) { sp->x = p->x + rr(-1, 1); sp->y = p->y; sp->vx = rr(-15, 15); sp->vy = rr(10, 40); sp->max = rr(0.3f, 0.6f); sp->r = 1; sp->g = 0.6f; sp->b = 0.25f; sp->drag = 0.9f; sp->bright = 0.5f; }
        if (p->vy > -20) { burst(t, p); continue; }
        ps[nn++] = *p; continue;
      }
      if (p->life > p->max) continue;
      float g = p->kind == 2 ? 70 : 55;
      float dg = slow > 1 ? powf(p->drag, 1.0f / slow) : p->drag;
      p->vx *= dg; p->vy = p->vy * dg + g * dt; p->x += p->vx * dt; p->y += p->vy * dt;
      float k = 1 - p->life / p->max; float a = p->bright * (k < 0.3f ? k / 0.3f : 1) * (0.55f + 0.45f * k);
      if (p->life < 0.08f) a *= 2.2f; // แตกสว่างวาบ
      if (p->strobe && ((int)(p->life * 22 + i) & 1)) a *= 0.08f;
      if (mode == 1 && p->life / p->max > 0.55f) { // ช่วงท้าย: กลายเป็นประกายทองระยิบ ค่อยๆ ร่วง
        float q = (p->life / p->max - 0.55f) / 0.45f;
        p->r += (1.0f - p->r) * 0.04f; p->g += (0.82f - p->g) * 0.04f; p->b += (0.5f - p->b) * 0.04f;
        if (frand() < 0.35f + 0.3f * q) a *= 0.25f; else a *= 1.9f;
      }
      float wr = p->r + (1 - p->r) * 0.35f * (p->life < 0.3f), wg = p->g + (1 - p->g) * 0.35f * (p->life < 0.3f), wb = p->b + (1 - p->b) * 0.35f * (p->life < 0.3f);
      splat(p->x, p->y, wr * a, wg * a, wb * a);
      if (mode == 1 && p->life > 0.15f && frand2() < 0.22f / slow * 1.4f) { // สะเก็ดไฟหลุดจากดาวพลุ (หางระยิบ)
        P *c = add(); if (c) { c->x = p->x; c->y = p->y; c->vx = p->vx * 0.15f + rr2(-12, 12); c->vy = p->vy * 0.15f + rr2(-6, 14);
          c->max = rr2(0.25f, 0.55f); c->r = 1; c->g = 0.75f; c->b = 0.4f; c->drag = 0.9f; c->bright = 0.3f * a; c->kind = 9; } }
      if (p->split && p->life > 0.7f) { // แตกซ้ำเป็น 4 ทาง
        for (int s = 0; s < 4; s++) { P *c = add(); if (!c) break; *c = *p; c->split = 0; c->life = 0; c->max = 0.7f;
          float aa = 1.5708f * s + 0.78f; c->vx = p->vx * 0.3f + 60 * cosf(aa); c->vy = p->vy * 0.3f + 60 * sinf(aa); }
        continue;
      }
      ps[nn++] = *p;
    }
    np = nn;
    // ควัน: ขยายตัว ลอยช้าๆ จางลง -> ความหนาแน่นที่ 1/4 ความละเอียด
    if (ns) {
      memset(smk, 0, sizeof(smk));
      for (int i = 0; i < ns; i++) { S *q = &sm[i];
        q->vx *= powf(0.90f, 1.0f / slow); q->vy = q->vy * powf(0.90f, 1.0f / slow) + 4 * dt; q->x += q->vx * dt; q->y += q->vy * dt;
        q->r += 9 * dt; q->a *= powf(0.995f, 1.0f / slow);
        int cx = (int)(q->x / 4), cy = (int)(q->y / 4), rq = (int)(q->r / 4) + 1; float inv = 1.0f / ((q->r / 4) * (q->r / 4) + 1);
        for (int yy = cy - rq * 2; yy <= cy + rq * 2; yy++) for (int xx = cx - rq * 2; xx <= cx + rq * 2; xx++) {
          if (xx < 0 || yy < 0 || xx >= QW || yy >= QH) continue;
          float d2 = (xx - cx) * (xx - cx) + (yy - cy) * (yy - cy); smk[yy][xx] += q->a * 0.05f * expf(-d2 * inv); }
      }
    }
    // แสงฟุ้ง: ย่อ 1/4 แล้วเบลอ
    for (int y = 0; y < QH; y++) for (int x = 0; x < QW; x++) for (int c = 0; c < 3; c++) {
      float s = 0; for (int yy = 0; yy < 4; yy++) for (int xx = 0; xx < 4; xx++) s += fw[y * 4 + yy][x * 4 + xx][c]; q1[y][x][c] = s / 16; }
    for (int pass = 0; pass < 3; pass++) {
      for (int y = 0; y < QH; y++) for (int x = 0; x < QW; x++) for (int c = 0; c < 3; c++) {
        float s = 0; int n2 = 0; for (int d = -2; d <= 2; d++) { int xx = x + d; if (xx >= 0 && xx < QW) { s += q1[y][xx][c]; n2++; } } q2[y][x][c] = s / n2; }
      for (int y = 0; y < QH; y++) for (int x = 0; x < QW; x++) for (int c = 0; c < 3; c++) {
        float s = 0; int n2 = 0; for (int d = -2; d <= 2; d++) { int yy = y + d; if (yy >= 0 && yy < QH) { s += q2[yy][x][c]; n2++; } } q1[y][x][c] = s / n2; }
    }
    flash *= 0.82f;
    for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) {
      int sy = y, refl = y >= HOR;
      if (refl) { sy = (int)(2 * HOR - y + 3 * sinf(y * 0.35f + t * 4)); if (sy < 0) sy = 0; }
      int sx = refl ? x + (int)(2.5f * sinf(y * 0.21f + t * 3)) : x; if (sx < 0) sx = 0; if (sx >= W) sx = W - 1;
      float gq = 2.4f; float m = refl ? 0.5f : 1.0f;
      for (int c = 0; c < 3; c++) {
        float fwv = sy < HOR ? fw[sy][sx][c] + gq * q1[sy / 4 < QH ? sy / 4 : QH - 1][sx / 4][c] : 0;
        float fl = flash * (c == 0 ? fr : c == 1 ? fg : fb) * 0.10f * (1 - (float)(sy < HOR ? sy : HOR) / HOR * 0.5f);
        float sd = ns ? smk[sy / 4 < QH ? sy / 4 : QH - 1][sx / 4] : 0; if (sd > 0.6f) sd = 0.6f;
        float lit = sy < HOR ? q1[sy / 4 < QH ? sy / 4 : QH - 1][sx / 4][c] : 0;
        fl += sd * (0.010f + lit * 1.6f + flash * 0.04f);
        float v = bg[y][x][c] + m * (fwv + fl);
        if (refl) v = bg[y][x][c] * 0.6f + m * (fwv + fl);
        v = v / (1 + v * 0.35f);       // ไม่ให้แสงจ้าจนขาวโพลน
        v = powf(v > 1 ? 1 : v, 0.85f);
        float gr = mode == 1 ? (frand2() - 0.5f) * 0.012f : 0;  // เม็ดภาพเหมือนกล้องจริง
        v += gr; if (v < 0) v = 0; if (v > 1) v = 1;
        out[y][x][c] = (unsigned char)(v * 255);
      }
    }
    fwrite(out, 1, sizeof(out), stdout);
  }
  fclose(ev);
  return 0;
}
