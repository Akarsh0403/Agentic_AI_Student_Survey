// SWE 645 HW3 - Student Survey | Author: Akarsh Reddy Sattu
// Table of all recorded surveys with Edit and Delete actions per row.
export default function SurveyList({ surveys, onEdit, onDelete }) {
  if (!surveys.length) return <div className="card empty">No surveys recorded yet.</div>;

  return (
    <div className="card table-wrap">
      <h2>All Surveys ({surveys.length})</h2>
      <table>
        <thead>
          <tr>
            <th>#</th><th>Name</th><th>Address</th><th>Phone</th><th>Email</th><th>Date</th>
            <th>Liked most</th><th>Interest</th><th>Recommend</th><th></th>
          </tr>
        </thead>
        <tbody>
          {surveys.map((s) => (
            <tr key={s.id}>
              <td>{s.id}</td>
              <td>{s.first_name} {s.last_name}</td>
              <td>{s.street_address}, {s.city}, {s.state} {s.zip}</td>
              <td>{s.telephone}</td>
              <td>{s.email}</td>
              <td className="nowrap">{s.survey_date}</td>
              <td>{s.liked_most.join(", ") || "—"}</td>
              <td>{s.interest_source || "—"}</td>
              <td>{s.recommendation || "—"}</td>
              <td className="row-actions">
                <button onClick={() => onEdit(s)}>Edit</button>
                <button className="danger" onClick={() => onDelete(s.id)}>Delete</button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
