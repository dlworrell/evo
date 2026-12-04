// Drives the Ghidra bridge's regex matcher with hostile patterns and values.
// regex_time_limit.mjs splices the bridge's own regexMatcher, the timeout and
// stack-exhaustion factories and BoundedRegexInput in at the marker below, so
// the code under test is the shipped source, compiled without Ghidra.
//
// Input: a line with the number of values, one base64 value per line, then
// one case per line, "<base64 pattern>\t<value index>".
// Output: one line per case, "<index>\t<outcome>\t<elapsed ms>[\t<detail>]",
// where outcome is match, no-match, a RequestFailure code, or crash.
import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.regex.Pattern;
import java.util.regex.PatternSyntaxException;

public final class RegexProbe {
    private interface ValueMatcher {
        boolean matches(String value);
    }

    private static final class RequestFailure extends RuntimeException {
        private final String code;

        RequestFailure(String code, String message) {
            super(message);
            this.code = code;
        }
    }

    /*BRIDGE_SNIPPETS*/

    public static void main(String[] args) throws Exception {
        Base64.Decoder decoder = Base64.getDecoder();
        BufferedReader reader = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
        String[] values = new String[Integer.parseInt(reader.readLine())];
        for (int item = 0; item < values.length; item++)
            values[item] = new String(decoder.decode(reader.readLine()), StandardCharsets.UTF_8);
        String line;
        int index = 0;
        StringBuilder out = new StringBuilder();
        while ((line = reader.readLine()) != null) {
            if (line.isEmpty()) continue;
            int tab = line.indexOf('\t');
            String expression = new String(decoder.decode(line.substring(0, tab)), StandardCharsets.UTF_8);
            String value = values[Integer.parseInt(line.substring(tab + 1))];
            long started = System.nanoTime();
            String outcome;
            String detail = "";
            try {
                ValueMatcher matcher = regexMatcher(expression, true);
                boolean bounded = matcher.matches(value);
                outcome = bounded ? "match" : "no-match";
                // A bounded match that finished must equal plain matching.
                boolean plain = Pattern.compile(expression).matcher(value).find();
                if (plain != bounded) {
                    outcome = "crash";
                    detail = "bounded " + bounded + " but plain " + plain;
                }
            }
            catch (RequestFailure failure) {
                outcome = failure.code;
                if (failure.code.equals("regex_search_timed_out") && !failure.getMessage().startsWith("Regex search timed out"))
                    detail = "unclear message: " + failure.getMessage();
            }
            catch (Throwable thrown) {
                outcome = "crash";
                detail = thrown.getClass().getName() + ": " + String.valueOf(thrown.getMessage()).replace('\n', ' ').replace('\t', ' ');
            }
            long elapsed = (System.nanoTime() - started) / 1_000_000L;
            out.append(index).append('\t').append(outcome).append('\t').append(elapsed);
            if (!detail.isEmpty())
                out.append('\t').append(detail.length() > 300 ? detail.substring(0, 300) : detail);
            out.append('\n');
            index++;
            if (out.length() > 1 << 16) {
                System.out.print(out);
                System.out.flush();
                out.setLength(0);
            }
        }
        System.out.print(out);
        System.out.flush();
    }
}
