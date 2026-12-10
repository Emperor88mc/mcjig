package dev.mcjig.blindspot;

import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.mockbukkit.mockbukkit.MockBukkit;
import org.mockbukkit.mockbukkit.ServerMock;
import org.mockbukkit.mockbukkit.command.ConsoleCommandSenderMock;

/**
 * The green half of the demo. Same command, same assertion as real_server_check.py: after the
 * off-thread placement the plugin must report finished=true.
 */
class BlindspotMockTest {

    private ServerMock server;
    private BlindspotPlugin plugin;

    @BeforeEach
    void setUp() {
        server = MockBukkit.mock();
        server.addSimpleWorld("world");
        plugin = MockBukkit.load(BlindspotPlugin.class);
    }

    @AfterEach
    void tearDown() {
        MockBukkit.unmock();
    }

    @Test
    @DisplayName("the off-thread worker runs to completion")
    void offThreadWorkerCompletes() throws InterruptedException {
        ConsoleCommandSenderMock console = server.getConsoleSender();

        plugin.getCommand("blindspot").execute(console, "blindspot", new String[] {"demo"});
        Thread.sleep(500);
        plugin.getCommand("blindspot").execute(console, "blindspot", new String[] {"check"});

        console.nextMessage(); // "scheduling off-thread placement"
        String check = console.nextMessage();
        assertTrue(check.contains("finished=true"), "expected a completed worker, got: " + check);
    }
}