import static org.junit.Assert.assertEquals;
import org.junit.Test;

public class PriceTest {
    @Test public void quantityBreak() {
        assertEquals(800, Price.cents(8));
        assertEquals(900, Price.cents(10));
    }
}
