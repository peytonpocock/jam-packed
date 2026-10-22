// motion.glsl
// Remembers how recently each part of the camera picture moved.
// Output: red = this frame's brightness (compared against next frame), green = activity
// (1 just after movement, fading towards 0 the longer that spot stays still).
//
// Input 0: raw source (same one presence.glsl reads)
// Input 1: this shader's own previous frame (feedback)

uniform vec4 uMo;   // x Mirror, y decay per frame, z motion sensitivity

layout(location = 0) out vec4 fragColor;

vec2 fillUV(vec2 uv, vec2 srcRes)
{
    vec2 dstRes = uTDOutputInfo.res.zw;
    float sa = srcRes.x / srcRes.y;
    float da = dstRes.x / dstRes.y;
    vec2 c = uv - 0.5;
    if (da > sa) c.y *= sa / da; else c.x *= da / sa;
    return c + 0.5;
}

void main()
{
    vec2 uv = vUV.st;
    if (uMo.x > 0.5) uv.x = 1.0 - uv.x;
    uv = fillUV(uv, uTD2DInfos[0].res.zw);
    vec4 prev = texture(sTD2DInputs[1], vUV.st);

    // a little blur so camera noise doesn't count as movement
    vec2 px = uTD2DInfos[0].res.xy * 2.0;
    vec3 col = texture(sTD2DInputs[0], uv).rgb * 0.4
             + texture(sTD2DInputs[0], uv + vec2(px.x, 0.0)).rgb * 0.15
             + texture(sTD2DInputs[0], uv - vec2(px.x, 0.0)).rgb * 0.15
             + texture(sTD2DInputs[0], uv + vec2(0.0, px.y)).rgb * 0.15
             + texture(sTD2DInputs[0], uv - vec2(0.0, px.y)).rgb * 0.15;
    float lum = dot(col, vec3(0.299, 0.587, 0.114));

    float thr = mix(0.08, 0.01, clamp(uMo.z, 0.0, 1.0));
    float moved = smoothstep(thr, thr * 2.5, abs(lum - prev.r));
    float activity = max(moved, prev.g * clamp(uMo.y, 0.0, 1.0));

    fragColor = TDOutputSwizzle(vec4(lum, activity, 0.0, 1.0));
}
