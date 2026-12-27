// SWE 645 Extra Credit - Agentic Student Survey | Author: Akarsh Reddy Sattu
// Top-level component: switches between New Survey, All Surveys, and the AI Survey Assistant chat view.
import { useEffect, useState } from "react";
import SurveyForm from "./components/SurveyForm.jsx";
import SurveyList from "./components/SurveyList.jsx";
import AiAssistant from "./components/AiAssistant.jsx";
import { createSurvey, deleteSurvey, listSurveys, updateSurvey } from "./api.js";

export default function App() {
  const [view, setView] = useState("ai"); // "ai" | "form" | "list"
  const [surveys, setSurveys] = useState([]);
  const [editing, setEditing] = useState(null);
  const [message, setMessage] = useState(null); // {type, text}

  const flash = (type, text) => {
    setMessage({ type, text });
    setTimeout(() => setMessage(null), 4000);
  };

  const refresh = async () => {
    try {
      setSurveys(await listSurveys());
    } catch (e) {
      flash("error", `Could not load surveys: ${e.message}`);
    }
  };

  useEffect(() => {
    if (view === "list") refresh();
  }, [view]);

  const handleSubmit = async (data) => {
    try {
      if (editing) {
        await updateSurvey(editing.id, data);
        flash("success", `Survey #${editing.id} updated.`);
        setEditing(null);
        setView("list");
      } else {
        const s = await createSurvey(data);
        flash("success", `Thanks! Survey #${s.id} submitted.`);
      }
      return true;
    } catch (e) {
      flash("error", e.message);
      return false;
    }
  };

  const handleDelete = async (id) => {
    if (!window.confirm(`Delete survey #${id}?`)) return;
    try {
      await deleteSurvey(id);
      flash("success", `Survey #${id} deleted.`);
      refresh();
    } catch (e) {
      flash("error", e.message);
    }
  };

  return (
    <div className={`container ${view === "ai" ? "container-wide" : ""}`}>
      <header>
        <h1>Campus Visit Survey</h1>
        <nav>
          <button
            className={view === "ai" ? "active" : ""}
            onClick={() => {
              setEditing(null);
              setView("ai");
            }}
          >
            AI Survey Assistant
          </button>
          <button
            className={view === "form" && !editing ? "active" : ""}
            onClick={() => {
              setEditing(null);
              setView("form");
            }}
          >
            New Survey
          </button>
          <button
            className={view === "list" ? "active" : ""}
            onClick={() => {
              setEditing(null);
              setView("list");
            }}
          >
            All Surveys
          </button>
        </nav>
      </header>

      {message && <div className={`alert ${message.type}`}>{message.text}</div>}

      {view === "ai" ? (
        <AiAssistant onDataMutated={refresh} />
      ) : view === "form" ? (
        <SurveyForm
          key={editing?.id ?? "new"}
          initial={editing}
          onSubmit={handleSubmit}
          onCancel={
            editing
              ? () => {
                  setEditing(null);
                  setView("list");
                }
              : null
          }
        />
      ) : (
        <SurveyList
          surveys={surveys}
          onEdit={(s) => {
            setEditing(s);
            setView("form");
          }}
          onDelete={handleDelete}
        />
      )}
    </div>
  );
}