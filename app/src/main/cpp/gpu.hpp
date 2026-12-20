#pragma once
#include <GLES3/gl3.h>
#include <algorithm>
#include <android/log.h>
#include <array>
#include <cmath>
#include <picorobot/scene.hpp>
#include <stdexcept>
#include <string>
#include <vector>

#define PRLOG(...) __android_log_print(ANDROID_LOG_INFO, "PicoRobot", __VA_ARGS__)
#define PRERR(...) __android_log_print(ANDROID_LOG_ERROR, "PicoRobot", __VA_ARGS__)
namespace gpu {
using namespace pr;
struct Matrix {
    float data[16]{};
    Matrix operator*(const Matrix& b) const {
        Matrix m;
        for (int col = 0; col < 4; ++col)
            for (int row = 0; row < 4; ++row)
                for (int k = 0; k < 4; ++k)
                    m.data[col * 4 + row] += data[k * 4 + row] * b.data[col * 4 + k];
        return m;
    }
    static Matrix frustum(float l, float r, float d, float u) {
        constexpr float n = .035f, f = 15.f;
        return {{2 / (r - l), 0, 0, 0, 0, 2 / (u - d), 0, 0, (r + l) / (r - l), (u + d) / (u - d),
                 -(f + n) / (f - n), -1, 0, 0, -2 * f * n / (f - n), 0}};
    }
    static Matrix view(const Pose& camera) {
        auto q = camera.r;
        auto x = q.rotate(right), y = q.rotate(up), z = q.rotate(-forward);
        return {{x.x, y.x, z.x, 0, x.y, y.y, z.y, 0, x.z, y.z, z.z, 0, -x.dot(camera.p),
                 -y.dot(camera.p), -z.dot(camera.p), 1}};
    }
};

struct Vertex {
    Vec p, n;
};
struct Geometry {
    std::vector<Vertex> vertices;
    std::vector<uint16_t> indices;
    void quad(uint16_t a, uint16_t b, uint16_t c, uint16_t d) {
        indices.insert(indices.end(), {a, b, c, a, c, d});
    }
    void cube(bool rounded) {
        // Subdivide only the edge bands, leaving a large planar centre on every face.
        float f[] = {-.5f, -.46485f, -.38f, .38f, .46485f, .5f};
        int count = rounded ? 6 : 2;
        for (Vec z : {right, -right, forward, -forward, up, -up}) {
            Vec x = (std::abs(z.z) > .5f ? right : up).cross(z), y = z.cross(x);
            auto start = uint16_t(vertices.size());
            for (int j = 0; j < count; ++j)
                for (int i = 0; i < count; ++i) {
                    Vec p =
                        z * .5f + x * (rounded ? f[i] : i - .5f) + y * (rounded ? f[j] : j - .5f);
                    Vec v{bounded(p.x, -.38f, .38f), bounded(p.y, -.38f, .38f),
                          bounded(p.z, -.38f, .38f)};
                    Vec normal = (p - v).normalized();
                    vertices.push_back(rounded ? Vertex{v + normal * .12f, normal} : Vertex{p, z});
                    if (i && j) {
                        uint16_t k = start + count * j + i;
                        quad(k - count - 1, k - count, k, k - 1);
                    }
                }
        }
    }
    void round(bool sphere) {
        constexpr int sides = 24;
        struct Row {
            float radius, height, nx, nz;
        };
        std::vector<Row> rows;
        if (sphere) {
            for (int i = 0; i <= 12; ++i) {
                float t = pi * (i / 12.f - .5f);
                rows.push_back({.5f * std::cos(t), .5f * std::sin(t), std::cos(t), std::sin(t)});
            }
        } else
            rows = {{0, -.5f, 0, -1},    {.468f, -.5f, 0, -1}, {.493f, -.49f, .70f, -.70f},
                    {.5f, -.462f, 1, 0}, {.5f, .462f, 1, 0},   {.493f, .49f, .70f, .70f},
                    {.468f, .5f, 0, 1},  {0, .5f, 0, 1}};
        for (int j = 0; j < int(rows.size()); ++j) {
            for (int i = 0; i <= sides; ++i) {
                float a = i * (2 * pi / sides);
                Vec dir{std::cos(a), std::sin(a), 0};
                auto row = rows[j];
                vertices.push_back(
                    {dir * row.radius + up * row.height, dir * row.nx + up * row.nz});
                if (j && i) {
                    auto k = uint16_t(vertices.size() - 1);
                    quad(k - sides - 2, k - sides - 1, k, k - 1);
                }
            }
        }
    }
};
struct Instance {
    Vec p, size;
    Quat r;
    Vec color;
    float surface;
    explicit Instance(const Part& v)
        : p(v.pose.p), size(v.size), r(v.pose.r),
          color{float(v.color >> 16 & 255) / 255.f, float(v.color >> 8 & 255) / 255.f,
                float(v.color & 255) / 255.f},
          surface(float(v.surface)) {}
};
inline GLuint linkProgram(const char* vert, const char* frag) {
    GLuint p = glCreateProgram();
    for (int j = 0; j < 2; ++j) {
        GLuint s = glCreateShader(j ? GL_FRAGMENT_SHADER : GL_VERTEX_SHADER);
        auto src = j ? frag : vert;
        glShaderSource(s, 1, &src, nullptr);
        glCompileShader(s);
        int ok = 0;
        glGetShaderiv(s, GL_COMPILE_STATUS, &ok);
        if (!ok) {
            char log[2048]{};
            glGetShaderInfoLog(s, sizeof(log), nullptr, log);
            throw std::runtime_error(log);
        }
        glAttachShader(p, s);
        glDeleteShader(s);
    }
    glLinkProgram(p);
    int ok = 0;
    glGetProgramiv(p, GL_LINK_STATUS, &ok);
    if (!ok) {
        char log[2048]{};
        glGetProgramInfoLog(p, sizeof(log), nullptr, log);
        throw std::runtime_error(log);
    }
    return p;
}
struct Batch {
    GLuint vao{}, vertex{}, elements{}, stream{};
    GLsizei indices = 0, lit = 0, casters = 0;
    std::vector<Instance> data;
    void initialize(Shape shape) {
        Geometry g;
        if (shape == Shape::Box || shape == Shape::Rounded)
            g.cube(shape == Shape::Rounded);
        else
            g.round(shape == Shape::Orb);
        indices = GLsizei(g.indices.size());
        glGenVertexArrays(1, &vao);
        glBindVertexArray(vao);
        glGenBuffers(1, &vertex);
        glBindBuffer(GL_ARRAY_BUFFER, vertex);
        glBufferData(GL_ARRAY_BUFFER, GLsizeiptr(g.vertices.size() * sizeof(Vertex)),
                     g.vertices.data(), GL_STATIC_DRAW);
        for (int j = 0; j < 2; ++j) {
            glEnableVertexAttribArray(j);
            glVertexAttribPointer(j, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                                  reinterpret_cast<void*>(j * sizeof(Vec)));
        }
        glGenBuffers(1, &elements);
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, elements);
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, GLsizeiptr(g.indices.size() * sizeof(uint16_t)),
                     g.indices.data(), GL_STATIC_DRAW);
        glGenBuffers(1, &stream);
        glBindBuffer(GL_ARRAY_BUFFER, stream);
        size_t offsets[] = {offsetof(Instance, p), offsetof(Instance, size), offsetof(Instance, r),
                            offsetof(Instance, color)};
        for (int j = 0; j < 4; ++j) {
            glEnableVertexAttribArray(2 + j);
            glVertexAttribPointer(2 + j, j >= 2 ? 4 : 3, GL_FLOAT, GL_FALSE, sizeof(Instance),
                                  reinterpret_cast<void*>(offsets[j]));
            glVertexAttribDivisor(2 + j, 1);
        }
        glBindVertexArray(0);
    }
    void upload(Shape shape, const std::vector<Part>& parts) {
        data.clear();
        for (auto& p : parts)
            if (p.shape == shape && p.shadow)
                data.emplace_back(p);
        casters = GLsizei(data.size());
        for (auto& p : parts)
            if (p.shape == shape && !p.shadow)
                data.emplace_back(p);
        lit = GLsizei(data.size());
        glBindBuffer(GL_ARRAY_BUFFER, stream);
        glBufferData(GL_ARRAY_BUFFER, lit * sizeof(Instance), data.data(), GL_STREAM_DRAW);
    }
    void draw(bool depth) const {
        glBindVertexArray(vao);
        glDrawElementsInstanced(GL_TRIANGLES, indices, GL_UNSIGNED_SHORT, nullptr,
                                depth ? casters : lit);
    }
    void release() {
        GLuint ids[] = {vertex, stream, elements};
        glDeleteBuffers(3, ids);
        glDeleteVertexArrays(1, &vao);
    }
};

constexpr auto vertexShader = R"GLSL(#version 300 es
precision highp float;
layout(location=0) in vec3 vert;
layout(location=1) in vec3 norm;
layout(location=2) in vec3 offset;
layout(location=3) in vec3 scale;
layout(location=4) in vec4 rotor;
layout(location=5) in vec4 material;
out vec3 pos;
out vec3 normal;
flat out vec4 paint;
uniform mat4 vp;
vec3 rotateVector(vec3 p){return p+2.*cross(rotor.xyz,cross(rotor.xyz,p)+rotor.w*p);}
void main(){
    pos=offset+rotateVector(vert*scale);
    normal=rotateVector(norm/scale);
    paint=material;
    gl_Position=vp*vec4(pos,1.);
})GLSL";
constexpr auto depthShader = R"GLSL(#version 300 es
precision highp float;
void main(){}
)GLSL";
constexpr auto fragmentShader = R"GLSL(#version 300 es
precision highp float;
in vec3 pos;
in vec3 normal;
flat in vec4 paint;
out vec4 color;
uniform highp sampler2DShadow depthMap;
uniform vec3 eye;
uniform vec3 cube;
uniform bool gammaOut;
uniform mat4 sunlight;

float grid(vec2 p){
    vec2 fw=max(fwidth(p),vec2(.0001));
    vec2 d=abs(fract(p-.5)-.5)/fw;
    return (1.-min(min(d.x,d.y),1.))*clamp(1.5-max(fw.x,fw.y)*4.,0.,1.);
}
float shadow(vec3 n){
    vec3 s=(sunlight*vec4(pos+n*.0007,1.)).xyz*.5+.5;
    if(any(lessThan(s.xy,vec2(.001)))||any(greaterThan(s.xy,vec2(.999))))return 1.;
    s.z-=.0008;
    vec2 off=vec2(.00061);
    return .25*(texture(depthMap,s+vec3(off,0.))+texture(depthMap,s-vec3(off,0.))+
             texture(depthMap,s+vec3(off.x,-off.y,0.))+texture(depthMap,s+vec3(-off.x,off.y,0.)));
}
vec3 lit(vec3 c,vec3 n,vec3 v,float metal,float rough){
    vec3 l=normalize(vec3(-.42,-.51,1.));
    vec3 h=normalize(v+l);
    float nl=max(0.,dot(n,l)),nv=max(.01,dot(n,v));
    float spec=max(dot(h,n),.0);
    float a=rough*rough;
    float denom=spec*spec*(a*a-1.)+1.;
    float distribution=a*a/(3.14159*denom*denom+.0001);
    float k=(rough+1.)*(rough+1.)*.125;
    float g=(nl/(nl*(1.-k)+k))*(nv/(nv*(1.-k)+k));
    vec3 f0=mix(vec3(.044),c,metal);
    vec3 fresnel=f0+(1.-f0)*pow(1.-max(dot(h,v),0.),5.);
    vec3 highlight=distribution*g*fresnel/(4.*max(nv*nl,.005));
    vec3 hemi=mix(vec3(.125,.166,.225),vec3(.47,.52,.58),n.z*.5+.5);
    float ao=.8+.2*smoothstep(.0,.055,pos.z);
    float shadowing=shadow(n);
    vec3 bounce=c*hemi*(1.-metal*.5)*ao;
    vec3 key=(c*(1.-metal)*.88+highlight*2.5)*nl*vec3(1.05,.98,.91)*(.13+.87*shadowing);
    vec3 rim=vec3(.57,.77,1.)*pow(max(.0,dot(n,normalize(vec3(.6,.9,.3)))),4.)*(.17+.6*metal);
    vec3 r=reflect(-v,n);
    float strip=smoothstep(.90,.96,dot(r,normalize(vec3(-.34,.3,.82))))+smoothstep(.92,.98,dot(r,normalize(vec3(.69,-.13,.57))));
    return key+bounce+rim+(fresnel*(.25+.65*strip+.3*max(0.,r.z)))*(1.-rough*.62);
}
void main(){
    vec3 n=normalize(normal),v=normalize(eye-pos);
    int id=int(paint.a+.5);
    vec3 c=paint.rgb*paint.rgb;
    if(id==4){
        c*=1.-.115*grid(pos.xy*40.)-.1*grid(pos.xy*10.);
        vec2 q=(pos.xy-cube.xy)/(.032+cube.z*.22);
        c*=1.-.53*exp(-dot(q,q)*.92)*clamp(1.1-4.*cube.z,.15,1.);
    }
    vec3 result;
    if(id==3||id==7)result=c*(id==3?1.13:1.);
    else if(id==5) result=c*(.8+.36*grid(pos.xy*4.)+.34*grid(pos.xy))*(1.-.8*exp(-dot(pos.xy,pos.xy)*1.6));
    else if(id==6)result=c*(.46+.65*smoothstep(-.6,1.9,pos.z)+.16*grid(vec2(pos.z*.95,0.3)));
    else{
        result=lit(c,n,v,id==1?.78:.02,id==1?.36:id==2?.69:id==4?.74:.42);
        result=result/(.94+result*.27);
    }
    float fog=smoothstep(1.4,5.,length(pos-eye));
    result=mix(result,vec3(.018,.036,.073),fog*.68);
    color=vec4(gammaOut?sqrt(max(vec3(0.),result)):result,1.);
})GLSL";
constexpr auto panelVert = R"GLSL(#version 300 es
precision highp float;
layout(location=0) in vec3 v;
layout(location=1) in vec2 tex;
uniform mat4 vp;
out vec2 uv;
void main(){gl_Position=vp*vec4(v,1.);uv=tex;})GLSL";
constexpr auto panelFrag = R"GLSL(#version 300 es
precision highp float;
uniform sampler2D atlas;
uniform bool gammaOut;
in vec2 uv;
out vec4 color;
void main(){vec4 c=texture(atlas,uv);if(c.a<.44)discard;
    vec3 col=c.rgb/max(.001,c.a);color=vec4(gammaOut?col:col*col,1.);}
)GLSL";
struct Renderer {
    Batch batches[int(Shape::Count)];
    GLuint program{}, depth{}, ui{}, shadowMap{}, shadowFbo{}, atlas{}, panelVao{}, panelVbo{};
    constexpr static int atlasW = 1800, atlasH = 1286;
    constexpr static int resolution = 1536;
    // Orthographic directional projection along (-.42,-.51,1).
    Matrix sun{{1.41f, 0, 0, 0, 0, 1.41f, 0, 0, .42f * 1.41f, .51f * 1.41f, -1.65f, 0, -.10f, -.12f,
                .69f, 1}};
    Vec block{};
    void initialize() {
        program = linkProgram(vertexShader, fragmentShader);
        depth = linkProgram(vertexShader, depthShader);
        ui = linkProgram(panelVert, panelFrag);
        for (int j = 0; j < int(Shape::Count); ++j)
            batches[j].initialize(Shape(j));
        glGenTextures(1, &shadowMap);
        glBindTexture(GL_TEXTURE_2D, shadowMap);
        glTexStorage2D(GL_TEXTURE_2D, 1, GL_DEPTH_COMPONENT24, resolution, resolution);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_MODE, GL_COMPARE_REF_TO_TEXTURE);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_COMPARE_FUNC, GL_LEQUAL);
        sampling(false);
        glGenFramebuffers(1, &shadowFbo);
        glBindFramebuffer(GL_FRAMEBUFFER, shadowFbo);
        glFramebufferTexture2D(GL_FRAMEBUFFER, GL_DEPTH_ATTACHMENT, GL_TEXTURE_2D, shadowMap, 0);
        GLenum none = GL_NONE;
        glDrawBuffers(1, &none);
        glReadBuffer(GL_NONE);
        if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE)
            throw std::runtime_error("Shadow target failed");
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
        glGenTextures(1, &atlas);
        glBindTexture(GL_TEXTURE_2D, atlas);
        glTexStorage2D(GL_TEXTURE_2D, 5, GL_RGBA8, atlasW, atlasH);
        sampling(true);
        struct Pt {
            Vec p;
            float u, v;
        };
        std::vector<Pt> list;
        for (auto& p : panels) {
            for (int k : {0, 2, 3, 0, 3, 1}) {
                float u = k & 1, v = k >> 1;
                list.push_back({p.point(u, v), (p.x + u * p.w) / atlasW, (p.y + v * p.h) / atlasH});
            }
        }
        glGenVertexArrays(1, &panelVao);
        glBindVertexArray(panelVao);
        glGenBuffers(1, &panelVbo);
        glBindBuffer(GL_ARRAY_BUFFER, panelVbo);
        glBufferData(GL_ARRAY_BUFFER, GLsizeiptr(sizeof(Pt) * list.size()), list.data(),
                     GL_STATIC_DRAW);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Pt), nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, sizeof(Pt),
                              reinterpret_cast<void*>(sizeof(Vec)));
        glEnableVertexAttribArray(1);
        glBindVertexArray(0);
    }
    static void sampling(bool mip) {
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER,
                        mip ? GL_LINEAR_MIPMAP_LINEAR : GL_LINEAR);
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR);
    }
    void setUI(const void* pixels) {
        glBindTexture(GL_TEXTURE_2D, atlas);
        glTexSubImage2D(GL_TEXTURE_2D, 0, 0, 0, atlasW, atlasH, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
        glGenerateMipmap(GL_TEXTURE_2D);
    }
    void prepare(const Scene& scene, Vec cube) {
        block = cube;
        for (int i = 0; i < int(Shape::Count); ++i)
            batches[i].upload(Shape(i), scene.parts);
        glEnable(GL_DEPTH_TEST);
        glDepthFunc(GL_LEQUAL);
        glEnable(GL_CULL_FACE);
        glCullFace(GL_BACK);
        glBindFramebuffer(GL_FRAMEBUFFER, shadowFbo);
        glViewport(0, 0, resolution, resolution);
        glClear(GL_DEPTH_BUFFER_BIT);
        glUseProgram(depth);
        matrix(depth, "vp", sun);
        glEnable(GL_POLYGON_OFFSET_FILL);
        glPolygonOffset(1.5f, 2);
        for (auto& b : batches)
            b.draw(true);
        glDisable(GL_POLYGON_OFFSET_FILL);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
    }
    static void matrix(GLuint prog, const char* name, const Matrix& m) {
        glUniformMatrix4fv(glGetUniformLocation(prog, name), 1, GL_FALSE, m.data);
    }
    void render(GLuint fbo, int width, int height, const Pose& camera, Matrix projection,
                bool gamma) {
        Matrix vp = projection * Matrix::view(camera);
        glBindFramebuffer(GL_FRAMEBUFFER, fbo);
        glViewport(0, 0, width, height);
        glClearColor(.02f, .04f, .08f, 1);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        glUseProgram(program);
        glEnable(GL_CULL_FACE);
        matrix(program, "vp", vp);
        matrix(program, "sunlight", sun);
        glUniform3f(glGetUniformLocation(program, "eye"), camera.p.x, camera.p.y, camera.p.z);
        glUniform3f(glGetUniformLocation(program, "cube"), block.x, block.y, block.z);
        glUniform1i(glGetUniformLocation(program, "gammaOut"), gamma);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, shadowMap);
        for (auto& b : batches)
            b.draw(false);
        glDisable(GL_CULL_FACE);
        glUseProgram(ui);
        matrix(ui, "vp", vp);
        glUniform1i(glGetUniformLocation(ui, "gammaOut"), gamma);
        glBindTexture(GL_TEXTURE_2D, atlas);
        glBindVertexArray(panelVao);
        glDrawArrays(GL_TRIANGLES, 0, 24);
        glBindVertexArray(0);
        GLenum depthAttachment = GL_DEPTH_ATTACHMENT;
        glInvalidateFramebuffer(GL_FRAMEBUFFER, 1, &depthAttachment);
        glBindFramebuffer(GL_FRAMEBUFFER, 0);
    }
    void release() {
        for (auto& b : batches)
            b.release();
        glDeleteFramebuffers(1, &shadowFbo);
        glDeleteBuffers(1, &panelVbo);
        glDeleteVertexArrays(1, &panelVao);
        glDeleteProgram(program);
        glDeleteProgram(depth);
        glDeleteProgram(ui);
        GLuint images[] = {shadowMap, atlas};
        glDeleteTextures(2, images);
    }
};
} // namespace gpu
