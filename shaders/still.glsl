// still.glsl
// Fades the parts of the body mask that haven't moved for a while, so a static
// background drops out and moving people keep their detail.
//
// Input 0: presence (red = body mask, green = depth tone)
// Input 1: motion (green = recent activity)

uniform vec4 uStill;   // x fade amount (0 off .. 1 full)

layout(location = 0) out vec4 fragColor;

void main()
{
    vec4 p = texture(sTD2DInputs[0], vUV.st);
    float act = texture(sTD2DInputs[1], vUV.st).g;
    float keep = mix(1.0, smoothstep(0.0, 0.6, act), clamp(uStill.x, 0.0, 1.0));
    fragColor = TDOutputSwizzle(vec4(p.rg * keep, p.ba));
}
