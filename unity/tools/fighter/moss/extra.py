# ---------------------------------------------------------------- hood hanging on the back
HD = np.array(HOOD); hr = np.linspace(0, 1, 19); k_ = np.linspace(0, 1, len(HD)); HD = np.stack([PchipInterpolator(k_, HD[:, c])(hr) for c in range(4)], 1); hn = 25; th = np.linspace(-np.pi / 2, np.pi / 2, hn); G = []
for r, w_, yb, ys in HD:
    x, y = np.sin(th) * w_ / S, ys + (yb - ys) * np.cos(th) ** .85; p_ = np.stack([x, y, np.full(hn, zr(r))], 1); e0, e1 = p_[0] * [.93, 1, 1] + [0, .004, 0], p_[-1] * [.93, 1, 1] + [0, .004, 0]; G.append(np.concatenate([[e0], p_, [e1]]))
G = np.array(G); m_ = G.shape[1]; F = quads(len(G), m_); X = G.reshape(-1, 3); nn = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]]); F = F if (nn[:, 1] * (X[F].mean(1)[:, 1] > .05)).sum() > 0 else F[:, ::-1]
nv_ = unit(np.stack([np.bincount(F.ravel(), np.repeat(np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])[:, c], 3), len(X)) for c in range(3)], 1)); uh = np.concatenate([[0], np.linspace(.04, .96, hn), [1]])
part("hood", X, F, np.stack(np.broadcast_arrays(uh[None], hr[:, None]), -1).reshape(-1, 2), "hood", np.tile(bone(spine_03=.80, neck_01=.20), (len(X), 1)), "body", side=0, nfix=nv_)
