// World space is oriented by the user's initial heading. Project directions
// into the room to keep the reflection fixed to the windows after recentering.
float3 N0 = normalize(NWorld.xyz);
float3 pigment = pow(max(0.0,Tint.rgb),2.2);
#if PR_ROBOT
float3 N = N0;
float rough = lerp(.405,Coating.x,saturate(GlowLevel.y));
float metal = lerp(.12,Coating.y,saturate(GlowLevel.y));
#else
float2 finish = lerp(Features.xy, SurfaceProfile.xy, SurfaceProfile.z);
float3 N = normalize(lerp(N0,Detail.xyz,saturate(finish.y)));
float rough = saturate(AlphaValue + (Microsurface-.5)*finish.y*.34);
float metal = saturate(finish.x);
pigment *= (Bias + Diffuse.rgb * ScaleRGB.rgb);
#endif
float3 V = normalize(VWorld.xyz);
float3 W = float3(Room.x,Room.y,0);
float3 T = float3(-Room.y,Room.x,0);
float3 worldDir = normalize(W*.64 - T*.61 + float3(0,0,.54));
float3 dome = float3(.52,.476,.436) + float3(.349,.329,.313)*N.z;
#if PR_ARCHITECTURE
float3 incoming = max(.004, Transport.rgb*4.75683);
incoming *= 1.0 + clamp(dot(N-N0,worldDir),-.5,.5)*.91;
#else
float3 incoming = dome + float3(.87,.89,.92)*saturate(dot(N,worldDir))
                + .081*saturate(dot(N,T-W));
// The imported volume is optional. It uses the native station axes and is
// shared by all material slots of a moving object, including the fingers.
float3 localN = float3(dot(N,T),dot(N,W),N.z);
float3 bounce = Ambient.rgb + localN.x*AlongX.rgb + localN.y*AlongY.rgb + localN.z*AlongZ.rgb;
float3 sun = float3(1.0,.844,.667)*max(0.0,dot(localN,SunVector.xyz));
float3 measured = max(Ambient.rgb*.135,bounce) + sun;
float blend = .85*smoothstep(.035,.26,Ambient.g);
incoming = lerp(incoming,measured,blend);
#endif
float3 R = reflect(-V,N);
float2 projected = float2(dot(R,T),dot(R,W));
float2 mapUV = float2(.5 + atan2(projected.x,projected.y+.000001)*.15915494, acos(clamp(R.z,-1.0,1.0))*.31830989);
float3 spec = Texture2DSampleLevel(Interior,InteriorSampler,mapUV,1.35 + rough*7.6).rgb * 4.75683;
float edge = pow(1-saturate(dot(N,V)),5);
float3 F0 = lerp(.034,pigment,metal);
float3 F = F0+(max(1-rough,F0)-F0)*edge;
float3 result = pigment*(1-metal)*(1-F)*incoming + spec*F*(1.0-rough*.53);
#if PR_ROBOT
result *= .205 + .795 * AlphaValue * AlphaValue;
result += 5.5 * GlowLevel.x * pigment;
#elif PR_ITEM
result *= .16 + .84 * Cavity.x * Cavity.x;
// The support hides part of the lower hemisphere from the object too.
// Evaluate this in local coordinates to keep millimetre-scale precision.
float separation = dot(Plane.xyz,float3(BodyXY.xy,Cavity.y)) + HeightOffset;
float nearSupport = 1.0-saturate(separation);
float blocked = .33*saturate(1.0-N0.z) + .50*saturate(-N0.z);
result *= 1.0-blocked*nearSupport*nearSupport;
#endif
float3 x = max(result,0.0)*.686*Room.z;
x *= lerp(.74,1.0,smoothstep(.013,.60,dot(x,float3(.21,.72,.07))));
// A bounded highlight shoulder, also used by the LDR mobile path.
return saturate((x*(1.68*x+.38))/(x*(1.57*x+1.07)+.39));
