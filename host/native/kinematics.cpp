#define PY_SSIZE_T_CLEAN
#include <Python.h>
#include <picorobot/model.hpp>

namespace {
const pr::Robot* selectRobot(const char* id, const char* hash, int arm) {
    for (const auto& p : pr::robots)
        if (p.id == id && p.fingerprint == hash && arm >= 0 && arm < p.arms)
            return &p;
    PyErr_SetString(PyExc_ValueError, "unknown arm or robot fingerprint, rebuild the companion");
    return nullptr;
}
PyObject* inverse(PyObject*, PyObject* args) {
    const char *id, *hash;
    int arm;
    pr::Target t;
    if (!PyArg_ParseTuple(args, "ssiffffffff", &id, &hash, &arm, &t.p.x, &t.p.y, &t.p.z, &t.close,
                          &t.r.x, &t.r.y, &t.r.z, &t.r.w))
        return nullptr;
    auto* p = selectRobot(id, hash, arm);
    if (!p)
        return nullptr;
    pr::Arm a;
    if (!pr::solve(*p, arm, t, a)) {
        PyErr_SetString(PyExc_ValueError, "unreachable tool pose or joint limit");
        return nullptr;
    }
    const int n = p->dof(arm);
    PyObject* out = PyTuple_New(n + 2);
    if (!out)
        return nullptr;
    for (int i = 0; i < n + 2; ++i)
        PyTuple_SET_ITEM(out, i, PyFloat_FromDouble(a.q[i < n ? i : 7 + i - n]));
    return out;
}
PyObject* forward(PyObject*, PyObject* args) {
    const char *id, *hash;
    int arm;
    PyObject* seq;
    if (!PyArg_ParseTuple(args, "ssiO", &id, &hash, &arm, &seq))
        return nullptr;
    auto* p = selectRobot(id, hash, arm);
    if (!p)
        return nullptr;
    if (!PyTuple_Check(seq) || PyTuple_GET_SIZE(seq) != p->dof(arm)) {
        PyErr_SetString(PyExc_ValueError, "wrong joint tuple size");
        return nullptr;
    }
    pr::Arm a;
    for (int j = 0; j < p->dof(arm); ++j) {
        a.q[j] = float(PyFloat_AsDouble(PyTuple_GET_ITEM(seq, j)));
        if (PyErr_Occurred())
            return nullptr;
        if (!std::isfinite(a.q[j])) {
            PyErr_SetString(PyExc_ValueError, "non-finite joint");
            return nullptr;
        }
    }
    auto pose = pr::forwardKinematics(*p, arm, a).tcp;
    return Py_BuildValue("(fffffff)", pose.p.x, pose.p.y, pose.p.z, pose.r.x, pose.r.y, pose.r.z,
                         pose.r.w);
}
PyMethodDef methods[] = {{"inverse", inverse, METH_VARARGS, "Solve a pose in metres and XYZW."},
                         {"forward", forward, METH_VARARGS, "Compute tool position and XYZW."},
                         {nullptr, nullptr, 0, nullptr}};
PyModuleDef module = {
    PyModuleDef_HEAD_INIT, "_kinematics", nullptr, -1, methods, nullptr, nullptr, nullptr, nullptr};
} // namespace
PyMODINIT_FUNC PyInit__kinematics() {
    return PyModule_Create(&module);
}
