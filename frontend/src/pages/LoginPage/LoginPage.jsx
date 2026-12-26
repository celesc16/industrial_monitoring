import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";

import { DEMO_CREDENTIALS } from "../../auth/auth";
import { useAuth } from "../../auth/AuthContext";

import styles from "./LoginPage.module.css";

export default function LoginPage() {
  const navigate = useNavigate();
  const { session, sessionExpired, loginWith, loginAs } = useAuth();

  const [pendingRole, setPendingRole] = useState(null);
  const [error, setError] = useState(null);

  if (session) {
    return <Navigate to="/dashboard" replace />;
  }

  async function handleLogin(pending, signIn) {
    setPendingRole(pending);
    setError(null);

    try {
      await signIn();
      navigate("/dashboard", { replace: true });
    } catch (err) {
      setError(
        err.message || "No se pudo iniciar sesión."
      );
    } finally {
      setPendingRole(null);
    }
  }

  function handleSubmit(event) {
    event.preventDefault();

    const data = new FormData(event.currentTarget);

    handleLogin("FORM", () =>
      loginWith({
        email: data.get("email").trim(),
        password: data.get("password"),
      })
    );
  }

  return (
    <div className={styles.page}>
      <div className={styles.card}>
        <header className={styles.header}>
          <span className={styles.brandIcon}>
            <i className="bi bi-activity" aria-hidden="true" />
          </span>

          <p className={styles.eyebrow}>
            Industrial Monitor
          </p>

          <h1 className={styles.title}>Acceso al panel</h1>

          <p className={styles.subtitle}>
            Ingresá con tu cuenta o elegí un perfil
            de demostración.
          </p>
        </header>

        {sessionExpired && !error && (
          <p className={styles.notice} role="status">
            Tu sesión venció. Volvé a ingresar.
          </p>
        )}

        <form className={styles.form} onSubmit={handleSubmit}>
          <label className={styles.field}>
            Email
            <input
              type="email"
              name="email"
              autoComplete="username"
              required
            />
          </label>

          <label className={styles.field}>
            Contraseña
            <input
              type="password"
              name="password"
              autoComplete="current-password"
              required
            />
          </label>

          <button
            type="submit"
            className={styles.submitButton}
            disabled={pendingRole !== null}
          >
            {pendingRole === "FORM" ? "Ingresando…" : "Ingresar"}
          </button>
        </form>

        <div className={styles.buttons}>
          {Object.entries(DEMO_CREDENTIALS).map(
            ([role, credentials]) => (
              <button
                key={role}
                type="button"
                className={`${styles.loginButton} ${
                  role === "ADMIN"
                    ? styles.adminButton
                    : ""
                }`}
                onClick={() =>
                  handleLogin(role, () => loginAs(role))
                }
                disabled={pendingRole !== null}
              >
                <i
                  className={`bi ${
                    pendingRole === role
                      ? "bi-arrow-repeat"
                      : role === "ADMIN"
                        ? "bi-person-gear"
                        : "bi-person"
                  }`}
                  aria-hidden="true"
                />

                <span>
                  <strong>
                    Ingresar como {credentials.label} (Demo)
                  </strong>

                  <small>
                    {role === "ADMIN"
                      ? "Control total de los equipos"
                      : "Acceso de solo lectura"}
                  </small>
                </span>
              </button>
            )
          )}
        </div>

        {error && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}

        <p className={styles.hint}>
          Cuentas demo precargadas: no hace falta
          registrarse.
        </p>
      </div>
    </div>
  );
}
